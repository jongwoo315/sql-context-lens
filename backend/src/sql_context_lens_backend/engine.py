from __future__ import annotations

import re
from collections import Counter, defaultdict, deque

from .data import EVAL_CASES, SCHEMA
from .models import (
    AnalyzeResponse,
    EvalCaseResult,
    EvalSummary,
    GeneratedSql,
    GroundingNote,
    GuardrailWarning,
    JoinStep,
    RankedColumn,
    RankedTable,
    SqlDebugResponse,
)

STOPWORDS = {
    "a", "an", "the", "for", "to", "of", "in", "by", "show", "give", "me", "what",
    "is", "are", "last", "this", "that", "with", "and", "from", "on", "how", "many",
}

TIME_HINTS = {"day", "daily", "week", "weekly", "month", "monthly", "quarter", "quarterly", "year", "yearly", "today", "yesterday"}
TENANT_HINTS = {"all tenants", "cross tenant", "global"}


def _tokenize(text: str) -> list[str]:
    tokens = re.findall(r"[a-zA-Z_]+", text.lower())
    return [token for token in tokens if token not in STOPWORDS]


def _schema_index() -> dict[str, dict]:
    indexed = {}
    for table in SCHEMA.tables:
        weighted_terms = Counter()
        for term in [table.name, *table.synonyms, *table.columns, table.description]:
            for token in _tokenize(term.replace("_", " ")):
                weighted_terms[token] += 1
        indexed[table.name] = {"table": table, "terms": weighted_terms}
    return indexed


INDEX = _schema_index()


def rank_tables(question: str) -> list[RankedTable]:
    question_tokens = _tokenize(question)
    question_token_set = set(question_tokens)
    scores = []
    for table_name, payload in INDEX.items():
        term_hits = []
        score = 0.0
        singular = table_name.rstrip("s")
        plural = f"{singular}s"
        for token in question_tokens:
            token_score = payload["terms"].get(token, 0)
            if token_score:
                score += token_score
                term_hits.append(token)
        if singular in question_token_set or plural in question_token_set or table_name in question_token_set:
            score += 2.5
            term_hits.append(table_name)
        if table_name == "order_items" and ({"product", "products"} & question_token_set):
            score += 2.0
            term_hits.append("product-order-bridge")
        if table_name == "orders" and ({"revenue", "payment", "payments", "product", "products", "region", "regions"} & question_token_set):
            score += 1.25
            term_hits.append("orders-join-anchor")
        if table_name == "payments" and "revenue" in question_token_set:
            score += 1.0
            term_hits.append("revenue-payment-signal")
        score += len(set(term_hits)) * 0.25
        scores.append(
            RankedTable(
                table=table_name,
                score=round(score, 2),
                matched_terms=sorted(set(term_hits)),
                rationale=f"Matched {len(set(term_hits))} schema term(s) from the question.",
            )
        )
    ranked = sorted(scores, key=lambda item: item.score, reverse=True)
    return [item for item in ranked if item.score > 0][:5] or ranked[:3]


def rank_columns(question: str, top_tables: list[str]) -> list[RankedColumn]:
    question_tokens = set(_tokenize(question))
    ranked_columns: list[RankedColumn] = []
    for table_name in top_tables:
        table = INDEX[table_name]["table"]
        for column in table.columns:
            col_tokens = set(_tokenize(column.replace("_", " ")))
            overlap = question_tokens & col_tokens
            score = float(len(overlap))
            if any(time_hint in question_tokens for time_hint in TIME_HINTS) and column.endswith("_at"):
                score += 0.5
            if score > 0:
                ranked_columns.append(
                    RankedColumn(
                        table=table_name,
                        column=column,
                        score=round(score, 2),
                        rationale=f"Overlap with question terms: {', '.join(sorted(overlap)) or 'time heuristic'}",
                    )
                )
    return sorted(ranked_columns, key=lambda item: item.score, reverse=True)[:8]


def _build_graph() -> dict[str, list[JoinStep]]:
    graph: dict[str, list[JoinStep]] = defaultdict(list)
    for table in SCHEMA.tables:
        for fk in table.foreign_keys:
            forward = JoinStep(
                from_table=table.name,
                to_table=fk.target_table,
                join_on=f"{table.name}.{fk.source_column} = {fk.target_table}.{fk.target_column}",
            )
            backward = JoinStep(
                from_table=fk.target_table,
                to_table=table.name,
                join_on=f"{table.name}.{fk.source_column} = {fk.target_table}.{fk.target_column}",
            )
            graph[table.name].append(forward)
            graph[fk.target_table].append(backward)
    return graph


GRAPH = _build_graph()


def plan_join_path(top_tables: list[str]) -> list[JoinStep]:
    if len(top_tables) < 2:
        return []
    start = top_tables[0]
    target = top_tables[1]
    queue = deque([(start, [])])
    seen = {start}
    while queue:
        node, path = queue.popleft()
        if node == target:
            return path
        for step in GRAPH.get(node, []):
            if step.to_table not in seen:
                seen.add(step.to_table)
                queue.append((step.to_table, [*path, step]))
    return []


def _has_time_scope(question: str) -> bool:
    lower = question.lower()
    return any(hint in lower for hint in TIME_HINTS) or any(phrase in lower for phrase in ["last 7", "last 30", "last 12", "today", "yesterday"])


def _needs_cross_tenant(question: str) -> bool:
    lower = question.lower()
    return any(hint in lower for hint in TENANT_HINTS)


def generate_sql(question: str, ranked_tables: list[RankedTable]) -> GeneratedSql:
    lower = question.lower()
    assumptions = [
        "Use :tenant_id as the default tenant scope unless the question explicitly requests cross-tenant analysis.",
        "Use the most semantically aligned timestamp column for time grouping.",
    ]

    if "revenue" in lower and "region" in lower:
        return GeneratedSql(
            sql="""SELECT
  date_trunc('month', payments.paid_at) AS month,
  regions.name AS region_name,
  sum(payments.amount) AS revenue
FROM payments
JOIN orders ON payments.order_id = orders.id
JOIN regions ON orders.region_id = regions.id
WHERE payments.status = 'paid'
  AND payments.tenant_id = :tenant_id
  AND payments.paid_at >= date_trunc('month', current_date) - interval '11 months'
GROUP BY 1, 2
ORDER BY 1, 2;""",
            assumptions=assumptions,
        )

    if "product" in lower and ("revenue" in lower or "top" in lower):
        return GeneratedSql(
            sql="""SELECT
  products.name AS product_name,
  sum(order_items.item_amount) AS revenue
FROM orders
JOIN order_items ON order_items.order_id = orders.id
JOIN products ON order_items.product_id = products.id
WHERE orders.tenant_id = :tenant_id
  AND orders.ordered_at >= date_trunc('quarter', current_date) - interval '1 quarter'
GROUP BY 1
ORDER BY revenue DESC
LIMIT 20;""",
            assumptions=assumptions,
        )

    if "payment" in lower and "failure" in lower:
        return GeneratedSql(
            sql="""SELECT
  date_trunc('week', payments.paid_at) AS week,
  count(*) FILTER (WHERE payments.status = 'failed')::float / nullif(count(*), 0) AS payment_failure_rate
FROM payments
JOIN orders ON payments.order_id = orders.id
WHERE payments.tenant_id = :tenant_id
  AND payments.paid_at >= current_date - interval '12 weeks'
GROUP BY 1
ORDER BY 1;""",
            assumptions=assumptions,
        )

    if "active" in lower and "campaign" in lower:
        return GeneratedSql(
            sql="""SELECT
  date_trunc('week', sessions.session_started_at) AS week,
  campaigns.channel,
  count(distinct sessions.user_id) AS weekly_active_users
FROM sessions
JOIN campaigns ON sessions.campaign_id = campaigns.id
JOIN users ON sessions.user_id = users.id
WHERE sessions.tenant_id = :tenant_id
  AND sessions.session_started_at >= current_date - interval '12 weeks'
GROUP BY 1, 2
ORDER BY 1, 2;""",
            assumptions=assumptions,
        )

    fallback_table = ranked_tables[0].table if ranked_tables else "orders"
    return GeneratedSql(
        sql=f"SELECT *\nFROM {fallback_table}\nWHERE tenant_id = :tenant_id\nLIMIT 100;",
        assumptions=[*assumptions, "Fallback SQL is intentionally conservative when intent coverage is low."],
    )


def build_grounding(ranked_tables: list[RankedTable], ranked_columns: list[RankedColumn], join_path: list[JoinStep]) -> list[GroundingNote]:
    notes = []
    for table in ranked_tables[:3]:
        notes.append(GroundingNote(source=f"table:{table.table}", evidence=f"Matched terms: {', '.join(table.matched_terms) or 'heuristic match'}"))
    for column in ranked_columns[:3]:
        notes.append(GroundingNote(source=f"column:{column.table}.{column.column}", evidence=column.rationale))
    for step in join_path:
        notes.append(GroundingNote(source=f"join:{step.from_table}->{step.to_table}", evidence=step.join_on))
    return notes


def debug_sql(question: str, sql: str) -> SqlDebugResponse:
    warnings: list[GuardrailWarning] = []
    failure_buckets: list[str] = []
    lower_sql = sql.lower()

    if "select *" in lower_sql:
        warnings.append(GuardrailWarning(code="select_star", message="SELECT * hides column intent and weakens grounding review."))
        failure_buckets.append("over-broad projection")

    if ":tenant_id" not in sql and not _needs_cross_tenant(question):
        warnings.append(GuardrailWarning(code="missing_tenant_scope", message="SQL is missing the default tenant guardrail."))
        failure_buckets.append("missing tenant filter")

    if not any(col in lower_sql for col in ["ordered_at", "paid_at", "session_started_at", "delivered_at", "created_at"]) and _has_time_scope(question):
        warnings.append(GuardrailWarning(code="missing_time_scope", message="Question implies time analysis but SQL has no supported time column."))
        failure_buckets.append("missing time filter")

    known_tables = {table.name for table in SCHEMA.tables}
    from_join_tokens = re.findall(r"(?:from|join)\s+([a-z_]+)", lower_sql)
    unknown_tables = [token for token in from_join_tokens if token not in known_tables]
    if unknown_tables:
        warnings.append(GuardrailWarning(code="unknown_identifier", message=f"Unknown table(s): {', '.join(sorted(set(unknown_tables)))}"))
        failure_buckets.append("schema drift / unknown identifier")

    valid_joins = {step.join_on.lower() for steps in GRAPH.values() for step in steps}
    for join_clause in re.findall(r"join\s+[a-z_]+\s+on\s+([^\n]+)", lower_sql):
        normalized = " ".join(join_clause.replace(";", "").split())
        if normalized not in valid_joins:
            warnings.append(GuardrailWarning(code="invalid_join", message=f"Join predicate not found in schema graph: {normalized}"))
            failure_buckets.append("invalid join path")

    return SqlDebugResponse(
        question=question,
        sql=sql,
        warnings=warnings,
        failure_buckets=sorted(set(failure_buckets)),
    )


def analyze_question(question: str) -> AnalyzeResponse:
    ranked_tables = rank_tables(question)
    top_table_names = [item.table for item in ranked_tables[:3]]
    ranked_columns = rank_columns(question, top_table_names)
    join_path = plan_join_path(top_table_names)
    generated_sql = generate_sql(question, ranked_tables)
    debug_result = debug_sql(question, generated_sql.sql)
    warnings = list(debug_result.warnings)

    if ranked_tables and ranked_tables[0].score < 2.0:
        warnings.append(GuardrailWarning(code="low_schema_confidence", message="Schema ranking confidence is low; review the retrieved tables before trusting the SQL."))
    if not _has_time_scope(question):
        warnings.append(GuardrailWarning(code="missing_time_scope", message="No time scope was specified. The generated SQL may need a bounded time window."))
    if _needs_cross_tenant(question) is False:
        warnings.append(GuardrailWarning(code="missing_tenant_scope", message="Cross-tenant analysis was not requested, so tenant scope remains a mandatory guardrail."))

    deduped_warnings = []
    seen = set()
    for warning in warnings:
        key = (warning.code, warning.message)
        if key not in seen:
            seen.add(key)
            deduped_warnings.append(warning)

    return AnalyzeResponse(
        question=question,
        ranked_tables=ranked_tables,
        ranked_columns=ranked_columns,
        join_path=join_path,
        generated_sql=generated_sql,
        grounding=build_grounding(ranked_tables, ranked_columns, join_path),
        warnings=deduped_warnings,
        failure_buckets=debug_result.failure_buckets,
    )


def run_evals() -> EvalSummary:
    results: list[EvalCaseResult] = []
    bucket_counts: Counter[str] = Counter()
    retrieval_hits = 0
    sql_hits = 0

    for case in EVAL_CASES:
        analysis = analyze_question(case.question)
        got_tables = {item.table for item in analysis.ranked_tables[:4]}
        missing_tables = [table for table in case.expected_tables if table not in got_tables]
        fragments_missing = [frag for frag in case.expected_sql_fragments if frag.lower() not in analysis.generated_sql.sql.lower()]
        if not missing_tables:
            retrieval_hits += 1
        if not fragments_missing:
            sql_hits += 1
        for bucket in analysis.failure_buckets:
            bucket_counts[bucket] += 1
        results.append(
            EvalCaseResult(
                name=case.name,
                question=case.question,
                table_hit=not missing_tables,
                missing_tables=missing_tables,
                sql_fragments_hit=not fragments_missing,
                missing_sql_fragments=fragments_missing,
                failure_buckets=analysis.failure_buckets,
            )
        )

    return EvalSummary(
        total_cases=len(EVAL_CASES),
        retrieval_hits=retrieval_hits,
        sql_hits=sql_hits,
        bucket_counts=dict(sorted(bucket_counts.items())),
        cases=results,
    )
