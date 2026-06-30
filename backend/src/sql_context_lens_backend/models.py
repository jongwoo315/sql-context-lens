from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class ForeignKey(BaseModel):
    source_column: str
    target_table: str
    target_column: str


class SchemaTable(BaseModel):
    name: str
    description: str
    synonyms: list[str] = Field(default_factory=list)
    columns: list[str]
    foreign_keys: list[ForeignKey] = Field(default_factory=list)


class SchemaGraph(BaseModel):
    domain: str
    tenant_guardrail: str
    time_columns: list[str]
    tables: list[SchemaTable]


class AnalyzeRequest(BaseModel):
    question: str


class SqlDebugRequest(BaseModel):
    question: str
    sql: str


class RankedTable(BaseModel):
    table: str
    score: float
    matched_terms: list[str]
    rationale: str


class RankedColumn(BaseModel):
    table: str
    column: str
    score: float
    rationale: str


class JoinStep(BaseModel):
    from_table: str
    to_table: str
    join_on: str


class GroundingNote(BaseModel):
    source: str
    evidence: str


class GuardrailWarning(BaseModel):
    code: Literal[
        "low_schema_confidence",
        "missing_time_scope",
        "missing_tenant_scope",
        "unknown_identifier",
        "invalid_join",
        "select_star",
    ]
    message: str


class GeneratedSql(BaseModel):
    sql: str
    assumptions: list[str]


class AnalyzeResponse(BaseModel):
    question: str
    ranked_tables: list[RankedTable]
    ranked_columns: list[RankedColumn]
    join_path: list[JoinStep]
    generated_sql: GeneratedSql
    grounding: list[GroundingNote]
    warnings: list[GuardrailWarning]
    failure_buckets: list[str]


class SqlDebugResponse(BaseModel):
    question: str
    sql: str
    warnings: list[GuardrailWarning]
    failure_buckets: list[str]


class EvalCase(BaseModel):
    name: str
    question: str
    expected_tables: list[str]
    expected_sql_fragments: list[str]


class EvalCaseResult(BaseModel):
    name: str
    question: str
    table_hit: bool
    missing_tables: list[str]
    sql_fragments_hit: bool
    missing_sql_fragments: list[str]
    failure_buckets: list[str]


class EvalSummary(BaseModel):
    total_cases: int
    retrieval_hits: int
    sql_hits: int
    bucket_counts: dict[str, int]
    cases: list[EvalCaseResult]
