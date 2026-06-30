from fastapi.testclient import TestClient

from sql_context_lens_backend.main import app

client = TestClient(app)


def test_healthcheck():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_analyze_revenue_question():
    response = client.post("/api/analyze", json={"question": "Show monthly paid revenue by region"})
    assert response.status_code == 200
    payload = response.json()
    top_tables = [item["table"] for item in payload["ranked_tables"][:3]]
    assert "payments" in top_tables
    assert "regions" in top_tables
    assert "sum(payments.amount)" in payload["generated_sql"]["sql"].lower()


def test_debug_sql_flags_guardrails():
    response = client.post(
        "/api/debug-sql",
        json={
            "question": "Show monthly paid revenue by region",
            "sql": "SELECT * FROM foo JOIN orders ON foo.id = orders.id",
        },
    )
    assert response.status_code == 200
    buckets = set(response.json()["failure_buckets"])
    assert "schema drift / unknown identifier" in buckets
    assert "missing tenant filter" in buckets


def test_eval_summary_runs():
    response = client.get("/api/evals")
    assert response.status_code == 200
    payload = response.json()
    assert payload["total_cases"] == 4
    assert payload["retrieval_hits"] >= 3
