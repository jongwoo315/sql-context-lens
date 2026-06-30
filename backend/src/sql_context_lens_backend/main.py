from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .data import SCHEMA
from .engine import analyze_question, debug_sql, run_evals
from .models import AnalyzeRequest, AnalyzeResponse, EvalSummary, SchemaGraph, SqlDebugRequest, SqlDebugResponse

app = FastAPI(title="SQL Context Lens API", version="0.1.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/api/schema", response_model=SchemaGraph)
async def schema() -> SchemaGraph:
    return SCHEMA


@app.post("/api/analyze", response_model=AnalyzeResponse)
async def analyze(request: AnalyzeRequest) -> AnalyzeResponse:
    return analyze_question(request.question)


@app.post("/api/debug-sql", response_model=SqlDebugResponse)
async def debug(request: SqlDebugRequest) -> SqlDebugResponse:
    return debug_sql(request.question, request.sql)


@app.get("/api/evals", response_model=EvalSummary)
async def evals() -> EvalSummary:
    return run_evals()


def main() -> None:
    import uvicorn

    uvicorn.run("sql_context_lens_backend.main:app", host="0.0.0.0", port=8000, reload=False)
