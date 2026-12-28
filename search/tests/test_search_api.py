"""Endpoint tests with Exa and the report service mocked (see conftest). Neither is ever really called."""

import httpx
import pytest

from app.models import SearchRequest
from app.exa_search import build_exa_kwargs

SCHEMA = {"type": "object", "properties": {"summary": {"type": "string"}}}


def test_recommended_request_only(client, fake_exa):
    res = client.post("/search", json={"query": "latest AI chips"})
    assert res.status_code == 200
    assert fake_exa.calls == [("latest AI chips", {"type": "auto", "contents": {"highlights": True}})]
    body = res.json()
    assert body["request_id"] == "req_fake_123"
    assert body["mode"] == "auto"
    assert body["output"] is None and body["extracted"] is None
    assert [r["url"] for r in body["results"]] == [
        "https://news.example.com/eu-ai-act-fines",
        "https://blog.example.org/ai-act-startups",
    ]
    assert body["results"][1]["highlights"] == []  # None from Exa -> empty list


def test_deep_request_sends_only_given_options(client, fake_exa):
    res = client.post(
        "/search",
        json={
            "query": "AI Act fines",
            "mode": "deep",
            "objective": "find enforcement figures",
            "system_prompt": "prefer official sources",
            "output_schema": "A short summary of the fines",
            "additional_queries": ["AI Act penalties"],
        },
    )
    assert res.status_code == 200
    _, kwargs = fake_exa.calls[0]
    assert kwargs == {
        "type": "deep",
        "contents": {"highlights": True},
        "objective": "find enforcement figures",
        "system_prompt": "prefer official sources",
        "output_schema": {"type": "text", "description": "A short summary of the fines"},
        "additional_queries": ["AI Act penalties"],
    }


def test_schema_name_returns_output_and_extracted_rows(client, fake_exa):
    res = client.post("/search", json={"query": "AI Act fines", "schema_name": "article_key_facts"})
    assert res.status_code == 200
    body = res.json()
    sent_schema = fake_exa.calls[0][1]["output_schema"]
    assert sent_schema["properties"].keys() == {"articles", "summary"}
    assert sent_schema["required"] == ["articles", "summary"]
    assert body["output"]["content"]["summary"].startswith("The AI Act sets high fines")
    assert body["output"]["grounding"][0]["confidence"] == "high"
    assert body["output"]["grounding"][0]["citations"][0]["url"] == "https://news.example.com/eu-ai-act-fines"
    assert body["extracted"]["rows"] == [
        {
            "url": "https://news.example.com/eu-ai-act-fines",
            "headline_fact": "AI Act fines reach up to 7% of global turnover",
            "key_figures": ["7%", "EUR 35 million"],
        },
        {"url": "https://blog.example.org/ai-act-startups", "headline_fact": "Sandboxes for SMEs", "key_figures": []},
    ]


def test_inline_schema_returns_output_without_extracted(client):
    body = client.post("/search", json={"query": "q", "output_schema": SCHEMA}).json()
    assert body["output"]["content"]["articles"]
    assert body["extracted"] is None


@pytest.mark.parametrize(
    "payload",
    [
        {"query": "q", "mode": "lite"},
        {"query": ""},
        {"query": "q", "additional_queries": ["q2"]},
        {"query": "q", "system_prompt": "s"},
        {"query": "q", "output_schema": SCHEMA, "schema_name": "article_key_facts"},
        {"query": "q", "schema_name": "nope"},
        {"query": "q", "output_schema": {"type": "object"}},
        {"query": "q", "include_domains": ["example.com"]},
    ],
)
def test_invalid_requests_never_reach_exa(client, fake_exa, fake_report, payload):
    res = client.post("/search", json=payload)
    assert res.status_code == 422
    assert res.json()["detail"]
    assert fake_exa.calls == []
    assert fake_report.calls == []


def test_exa_failure_is_502_and_only_recorded(client, fake_exa, fake_report):
    fake_exa.error = RuntimeError("rate limited")
    res = client.post("/search", json={"query": "q"})
    assert res.status_code == 502
    assert res.json()["detail"] == "Exa search failed: rate limited"
    assert fake_report.calls == [
        ("/reports/failed-searches",
         {"request": {"query": "q", "mode": "auto"}, "error": "Exa search failed: rate limited"})
    ]


def test_exa_failure_is_502_when_report_is_down(client, fake_exa, fake_report):
    fake_exa.error = RuntimeError("rate limited")
    fake_report.error = httpx.ConnectError("refused")
    res = client.post("/search", json={"query": "q"})
    assert res.status_code == 502
    assert "rate limited" in res.json()["detail"]


def test_completed_search_creates_a_report(client, fake_report):
    body = client.post("/search", json={"query": "q", "schema_name": "article_key_facts"}).json()
    assert (body.pop("report_id"), body.pop("report_error")) == (12, None)
    [(path, sent)] = fake_report.calls
    assert path == "/reports"
    assert sent["response"] == body  # unchanged, without the two report fields
    assert sent["request"]["schema_name"] == "article_key_facts"
    assert sent["request"]["output_schema"]["required"] == ["articles", "summary"]


def test_report_problem_does_not_fail_the_search(client, fake_report):
    fake_report.reply = httpx.Response(422, json={"detail": "the request has no outputSchema"})
    res = client.post("/search", json={"query": "q"})
    assert res.status_code == 200
    assert len(res.json()["results"]) == 2
    assert (res.json()["report_id"], res.json()["report_error"]) == (None, "the request has no outputSchema")
    assert [path for path, _ in fake_report.calls] == ["/reports"]  # called without a schema too


def test_missing_api_key_is_503(monkeypatch, fake_report):
    from fastapi.testclient import TestClient

    from app.main import app

    monkeypatch.delenv("EXA_API_KEY", raising=False)
    res = TestClient(app).post("/search", json={"query": "q"})
    assert res.status_code == 503
    assert fake_report.calls == []


def test_build_exa_kwargs_never_adds_unrequested_fields():
    assert build_exa_kwargs(SearchRequest(query="q", mode="deep")) == {
        "type": "deep",
        "contents": {"highlights": True},
    }


def test_health(client):
    assert client.get("/health").json() == {"status": "ok"}


def test_failing_extractor_does_not_fail_the_search(client, monkeypatch):
    import dataclasses

    from app import output_schemas

    definition = output_schemas.get("article_key_facts")
    broken = dataclasses.replace(definition, extractor=lambda content: 1 / 0)
    monkeypatch.setitem(output_schemas._REGISTRY, "article_key_facts", broken)
    res = client.post("/search", json={"query": "q", "schema_name": "article_key_facts"})
    assert res.status_code == 200
    assert res.json()["output"] is not None
    assert res.json()["extracted"] is None
