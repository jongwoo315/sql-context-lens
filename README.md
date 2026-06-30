# SQL Context Lens

Schema-aware Text-to-SQL debugger for wide production schemas.

SQL Context Lens makes **context construction** visible:
• ranks the tables and columns that best match a natural-language analytics question
• shows the join path used to ground SQL generation
• generates SQL with tenant/time guardrails
• debugs SQL with failure buckets like missing filters, unknown identifiers, and invalid joins
• ships with an evaluation endpoint so retrieval and grounding quality are measurable

## Why this matters for the data-service AI role

This project is a portfolio artifact for **practical knowledge systems and data-service AI**:
• **retrieval quality**: schema ranking surfaces the tables/columns most relevant to a question
• **grounding**: generated SQL cites the schema evidence it used
• **backend orchestration**: FastAPI coordinates ranking, join planning, SQL generation, and SQL lint/debug flows
• **evaluation/observability**: a built-in eval suite reports retrieval misses and SQL-debug buckets

## Stack

• `backend/` — FastAPI + uv-managed Python package
• `frontend/` — React SPA with Vite

## Workflow

1. Enter an analytics question such as “monthly paid revenue by region”.
2. The backend ranks schema context and proposes a join path.
3. SQL Context Lens generates grounded SQL with guardrails.
4. You can edit the SQL and run the debugger to spot context-construction failures.
5. The eval panel shows how the system performs on representative questions.

## Local run

### Backend

```bash
cd backend
uv sync
uv run uvicorn src.sql_context_lens_backend.main:app --reload --port 8000
```

### Frontend

```bash
cd frontend
npm install
npm run dev
```

The frontend expects the FastAPI API at `http://localhost:8000`.

## API highlights

• `POST /api/analyze` — rank schema context + generate SQL
• `POST /api/debug-sql` — bucket SQL failures
• `GET /api/evals` — run bundled evaluation cases
• `GET /api/schema` — inspect the demo schema graph
