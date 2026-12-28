"""POST /reports (PRD 005c). No network: the body carries the Exa response."""

import json
from pathlib import Path

from fastapi.testclient import TestClient

from app.main import app

FIXTURES = Path(__file__).parent / "fixtures"
SCHEMA = json.loads((FIXTURES / "article_key_facts.schema.json").read_text())
REQUEST = {"query": "How is AI changing work?", "mode": "auto", "schema_name": "article_key_facts",
           "output_schema": SCHEMA}

client = TestClient(app)


def body(request=None, response=None) -> dict:
    return {
        "request": REQUEST if request is None else request,
        "response": json.loads((FIXTURES / "auto.json").read_text()) if response is None else response,
    }


def test_returns_the_pdf():
    reply = client.post("/reports", json=body())

    assert reply.status_code == 200
    assert reply.headers["content-type"] == "application/pdf"
    assert reply.headers["content-disposition"] == 'attachment; filename="report.pdf"'
    assert reply.content.startswith(b"%PDF-")


def test_no_schema_is_unsupported():
    reply = client.post("/reports", json=body(request={"query": "q"}))

    assert reply.status_code == 422
    assert "outputSchema" in reply.json()["detail"]


def test_unknown_schema_shape_is_unsupported():
    reply = client.post("/reports", json=body(request={"query": "q", "output_schema": {"type": "text"}}))

    assert reply.status_code == 422
    assert "no transformation engine" in reply.json()["detail"]


def test_missing_output_gives_422():
    reply = client.post("/reports", json=body(response={"request_id": "r", "results": [], "output": None}))

    assert reply.status_code == 422
    assert isinstance(reply.json()["detail"], str)


def test_malformed_body_gives_422():
    reply = client.post("/reports", json={"request": {"mode": "auto"}})

    assert reply.status_code == 422
    assert isinstance(reply.json()["detail"], list)  # FastAPI's validation errors
