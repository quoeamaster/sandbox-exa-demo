"""Endpoint tests with Exa and the report service mocked (see conftest). Neither is ever really called."""

import httpx
import pytest
from exa_py.api import DeepSearchOutput

from app import output_schemas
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


def test_text_briefing_returns_the_text_and_reports_it(client, fake_exa, fake_report):
    fake_exa.output = DeepSearchOutput(content="Fines are rising.\n\nMore is to come.", grounding=[])
    body = client.post("/search", json={"query": "AI Act fines", "schema_name": "text_briefing"}).json()
    assert fake_exa.calls[0][1]["output_schema"] == output_schemas.TEXT_BRIEFING.schema
    assert body["output"]["content"] == "Fines are rising.\n\nMore is to come."
    assert body["extracted"] is None
    [(path, sent)] = fake_report.calls
    assert path == "/reports"
    assert sent["request"]["output_schema"] == output_schemas.TEXT_BRIEFING.schema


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
        {"query": "q", "schema_id": 1, "schema_name": "article_key_facts"},
        {"query": "q", "schema_id": 1, "output_schema": SCHEMA},
        {"query": "q", "schema_id": 0},
        {"query": "q", "schema_id": 2**63},
        {"query": "q", "schema_id": "1"},
        {"query": "q", "output_schema": {"type": "object", "properties": {"a": {"type": "object", "properties": ["x"]}}}},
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


# ---- saved schemas (PRD 011b) ----------------------------------------------------------------

SAVED = {"id": 12, "name": "my_schema", "description": "d", "recommended_mode": "auto", "schema": SCHEMA}


def test_search_with_a_saved_schema(client, fake_exa, fake_report):
    fake_report.replies["GET", "/schemas/12"] = httpx.Response(200, json=SAVED)
    res = client.post("/search", json={"query": "q", "schema_id": 12, "system_prompt": "s"})
    assert res.status_code == 200
    assert (res.json()["report_id"], res.json()["extracted"]) == (12, None)
    assert fake_exa.calls[0][1]["output_schema"] == SCHEMA
    assert [path for path, _ in fake_report.calls] == ["/schemas/12", "/reports"]
    assert fake_report.calls[1][1]["request"] == {
        "query": "q", "mode": "auto", "system_prompt": "s",
        "schema_id": 12, "schema_name": "my_schema", "output_schema": SCHEMA,
    }


def test_a_saved_schema_never_uses_the_extractor_of_a_built_in_one(client, fake_report):
    fake_report.replies["GET", "/schemas/12"] = httpx.Response(200, json=SAVED | {"name": "article_key_facts"})
    body = client.post("/search", json={"query": "q", "schema_id": 12}).json()
    assert body["output"]["content"]["articles"]
    assert body["extracted"] is None


def test_exa_failure_with_a_saved_schema_is_recorded(client, fake_exa, fake_report):
    fake_report.replies["GET", "/schemas/12"] = httpx.Response(200, json=SAVED)
    fake_exa.error = RuntimeError("rate limited")
    assert client.post("/search", json={"query": "q", "schema_id": 12}).status_code == 502
    path, sent = fake_report.calls[1]
    assert path == "/reports/failed-searches"
    assert (sent["request"]["schema_id"], sent["request"]["output_schema"]) == (12, SCHEMA)


def test_unknown_or_deleted_schema_id_is_422_before_exa(client, fake_exa, fake_report):
    fake_report.reply = httpx.Response(404, json={"detail": "output schema 12 does not exist"})
    res = client.post("/search", json={"query": "q", "schema_id": 12})
    assert (res.status_code, res.json()["detail"]) == (422, "schema_id: output schema 12 does not exist")
    assert fake_exa.calls == []


@pytest.mark.parametrize("problem", [httpx.ConnectError("x"), httpx.ReadTimeout("x"), httpx.Response(500)])
def test_report_problem_before_the_search_is_502_without_exa(client, fake_exa, fake_report, problem):
    if isinstance(problem, Exception):
        fake_report.error = problem
    else:
        fake_report.reply = problem
    assert client.post("/search", json={"query": "q", "schema_id": 12}).status_code == 502
    assert fake_exa.calls == []


def test_an_unfetched_schema_is_never_ignored():
    with pytest.raises(RuntimeError, match="not fetched"):
        build_exa_kwargs(SearchRequest(query="q", schema_id=12))
