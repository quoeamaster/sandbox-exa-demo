"""The /schemas endpoints, with the report service mocked (see conftest). They never call Exa."""

import httpx
import pytest
from fastapi.testclient import TestClient

from app import output_schemas
from app.main import app, require_exa_key


SCHEMA = {"type": "object", "properties": {"verdict": {"type": "string"}, "amount": {"type": "number"}}}
BODY = {"name": "company_funding", "description": "Funding per company", "recommended_mode": "deep", "schema": SCHEMA}
STORED = BODY | {"id": 12, "created_at": "2026-12-29T08:00:00Z", "updated_at": None}  # as `report` answers
ENTRY = BODY | {"id": 12, "has_extractor": False}  # as `search` answers
CHANGES = [("POST", "/schemas"), ("PUT", "/schemas/12"), ("DELETE", "/schemas/12")]


@pytest.fixture(autouse=True)
def no_saved_schemas(fake_report):
    fake_report.replies["GET", "/schemas"] = httpx.Response(200, json=[])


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
        "id": None,
        "name": "article_key_facts",
        "description": output_schemas.ARTICLE_KEY_FACTS.description,
        "recommended_mode": "auto",
        "schema": output_schemas.ARTICLE_KEY_FACTS.schema,
        "has_extractor": True,
    }
    assert "500 words" in entry["schema"]["properties"]["summary"]["description"]
    assert "summary" in entry["schema"]["required"]


def test_lists_text_briefing_the_default_of_the_webapp(schemas_client):
    [entry] = [s for s in schemas_client.get("/schemas").json() if s["name"] == "text_briefing"]
    assert entry["schema"]["type"] == "text"
    assert "500 words" in entry["schema"]["description"]
    assert (entry["id"], entry["recommended_mode"], entry["has_extractor"]) == (None, "auto", False)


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


def test_saved_schemas_follow_the_built_in_ones(schemas_client, fake_report):
    newer = STORED | {"id": 13}  # the same name twice
    fake_report.replies["GET", "/schemas"] = httpx.Response(200, json=[newer, STORED])
    body = schemas_client.get("/schemas").json()
    built_in = [None] * len(output_schemas.names())
    assert [s["id"] for s in body] == [*built_in, 13, 12]
    assert body[-1] == ENTRY


@pytest.mark.parametrize(
    ("method", "path", "status"), [("POST", "/schemas", 201), ("PUT", "/schemas/12", 200)]
)
def test_save_and_update(schemas_client, fake_report, method, path, status):
    fake_report.reply = httpx.Response(status, json=STORED)
    res = schemas_client.request(method, path, json=BODY)
    assert (res.status_code, res.json()) == (status, ENTRY)
    assert fake_report.methods == [method]
    [(called, sent)] = fake_report.calls
    assert (called, sent) == (path, BODY)
    assert list(sent["schema"]["properties"]) == ["verdict", "amount"]


def test_delete(schemas_client, fake_report):
    fake_report.reply = httpx.Response(204)
    res = schemas_client.delete("/schemas/12")
    assert (res.status_code, res.content) == (204, b"")
    assert (fake_report.methods, fake_report.calls) == (["DELETE"], [("/schemas/12", None)])


def test_mode_defaults_to_auto_and_texts_are_trimmed(schemas_client, fake_report):
    fake_report.reply = httpx.Response(201, json=STORED)
    schemas_client.post("/schemas", json={"name": " a ", "description": " b ", "schema": SCHEMA})
    assert fake_report.calls[0][1] == {
        "name": "a", "description": "b", "recommended_mode": "auto", "schema": SCHEMA
    }


@pytest.mark.parametrize(("method", "path"), CHANGES[:2])
@pytest.mark.parametrize(
    "change",
    [
        {"name": ""},
        {"name": "  "},
        {"name": "x" * 65},
        {"description": " "},
        {"description": "x" * 201},
        {"recommended_mode": "lite"},
        {"schema": "a text"},
        {"schema": None},
        {"schema": {"type": "object", "properties": {"a": {"type": "strng"}}}},
        {"id": 5},
    ],
)
def test_invalid_bodies_are_not_saved(schemas_client, fake_report, method, path, change):
    res = schemas_client.request(method, path, json=BODY | change)
    assert res.status_code == 422
    assert fake_report.calls == []


@pytest.mark.parametrize(
    "content",
    [
        b'{"name": "a",',
        b'{"name": "a", "description": "b", "schema": {"type": "text", "description": "c", "x": NaN}}',
        b'{"name": "a", "description": "b", "schema": {"type": "text", "description": "\\ud800"}}',
    ],
)
def test_invalid_json_is_not_saved(schemas_client, fake_report, content):
    res = schemas_client.post("/schemas", content=content, headers={"content-type": "application/json"})
    assert res.status_code == 422
    assert fake_report.calls == []


def test_the_message_names_the_field(schemas_client):
    articles = {"type": "array", "items": {"type": "object", "properties": {"price": {"type": "strng"}}}}
    body = BODY | {"schema": {"type": "object", "properties": {"articles": articles}}}
    assert '"articles[].price"' in schemas_client.post("/schemas", json=body).json()["detail"]


@pytest.mark.parametrize(("method", "path"), CHANGES[1:])
def test_unknown_or_deleted_schema_is_404(schemas_client, fake_report, method, path):
    fake_report.reply = httpx.Response(404, json={"detail": "output schema 12 does not exist"})
    res = schemas_client.request(method, path, json=BODY)
    assert (res.status_code, res.json()) == (404, {"detail": "output schema 12 does not exist"})


@pytest.mark.parametrize("schema_id", [0, -1, 2**63])
def test_an_id_out_of_range_is_404(schemas_client, fake_report, schema_id):
    assert schemas_client.put(f"/schemas/{schema_id}", json=BODY).status_code == 404
    assert schemas_client.delete(f"/schemas/{schema_id}").status_code == 404
    assert fake_report.calls == []


@pytest.mark.parametrize(("method", "path"), [("GET", "/schemas"), *CHANGES])
@pytest.mark.parametrize(
    ("problem", "message"),
    [
        (httpx.ConnectError("refused"), "unreachable"),
        (httpx.ReadTimeout("slow"), "within 10 s"),
        (httpx.Response(500, text="broken"), "HTTP 500"),
    ],
)
def test_report_problems_are_502(schemas_client, fake_report, method, path, problem, message):
    fake_report.replies.clear()
    if isinstance(problem, Exception):
        fake_report.error = problem
    else:
        fake_report.reply = problem
    res = schemas_client.request(method, path, json=BODY)
    assert res.status_code == 502
    assert message in res.json()["detail"]


def test_an_unusable_entry_from_report_is_502(schemas_client, fake_report):
    fake_report.replies["GET", "/schemas"] = httpx.Response(200, json=[{"id": 1}])
    assert schemas_client.get("/schemas").status_code == 502


@pytest.mark.parametrize(("method", "path"), CHANGES)
def test_changes_need_an_api_key(monkeypatch, fake_report, method, path):
    monkeypatch.delenv("EXA_API_KEY", raising=False)
    assert TestClient(app).request(method, path, json=BODY).status_code == 503
    assert fake_report.calls == []
