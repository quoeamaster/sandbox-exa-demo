"""GET /schemas: lists the output-schema repository; 503 when EXA_API_KEY is unset. Never calls Exa."""

import pytest
from fastapi.testclient import TestClient

from app import output_schemas
from app.main import app, require_exa_key


@pytest.fixture
def schemas_client():
    app.dependency_overrides[require_exa_key] = lambda: None  # unit tests only: skip the key check
    yield TestClient(app)
    app.dependency_overrides.clear()


def test_lists_article_key_facts_with_its_schema(schemas_client):
    res = schemas_client.get("/schemas")
    assert res.status_code == 200
    body = res.json()
    assert [s["name"] for s in body] == output_schemas.names()
    entry = next(s for s in body if s["name"] == "article_key_facts")
    assert entry == {
        "name": "article_key_facts",
        "description": output_schemas.ARTICLE_KEY_FACTS.description,
        "recommended_mode": "auto",
        "schema": output_schemas.ARTICLE_KEY_FACTS.schema,
        "has_extractor": True,
    }
    assert "500 words" in entry["schema"]["properties"]["summary"]["description"]
    assert "summary" in entry["schema"]["required"]


def test_lists_are_sorted_and_flag_missing_extractor(schemas_client, monkeypatch):
    extra = output_schemas.OutputSchemaDef(
        name="aaa_text_summary",
        description="Plain-text summary",
        schema={"type": "text", "description": "a short summary"},
        recommended_mode="deep",
    )
    monkeypatch.setitem(output_schemas._REGISTRY, extra.name, extra)
    body = schemas_client.get("/schemas").json()
    assert body[0]["name"] == "aaa_text_summary"
    assert body[0]["has_extractor"] is False
    assert body[0]["recommended_mode"] == "deep"


def test_missing_api_key_is_503(monkeypatch):
    monkeypatch.delenv("EXA_API_KEY", raising=False)
    res = TestClient(app).get("/schemas")
    assert res.status_code == 503
    assert res.json() == {"detail": "EXA_API_KEY is not set"}


def test_set_api_key_lists_schemas_without_override(monkeypatch):
    monkeypatch.setenv("EXA_API_KEY", "test-key-not-used")  # /schemas never calls Exa
    res = TestClient(app).get("/schemas")
    assert res.status_code == 200
    assert "article_key_facts" in [s["name"] for s in res.json()]
