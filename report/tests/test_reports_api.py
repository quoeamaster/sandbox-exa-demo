"""The /reports endpoints (PRD 005c, 005d). No network: the body carries the Exa response."""

import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app import database, main
from app.main import app

FIXTURES = Path(__file__).parent / "fixtures"
SCHEMA = json.loads((FIXTURES / "article_key_facts.schema.json").read_text())
REQUEST = {"query": "How is AI changing work?", "mode": "auto", "schema_name": "article_key_facts",
           "output_schema": SCHEMA}


@pytest.fixture
def client():
    """`with` runs the start-up code, which creates the database."""
    with TestClient(app) as test_client:
        yield test_client


def body(request=None, response=None) -> dict:
    return {
        "request": REQUEST if request is None else request,
        "response": json.loads((FIXTURES / "auto.json").read_text()) if response is None else response,
    }


def test_start_creates_the_database(client, reports_dir):
    assert (reports_dir / "reports.db").is_file()
    assert client.get("/reports").json() == []


def test_saves_the_pdf_and_its_record(client, reports_dir):
    sent = body()
    reply = client.post("/reports", json=sent)

    assert reply.status_code == 201
    assert reply.json() == {"report_id": 1}
    assert (reports_dir / "000001/report.pdf").read_bytes().startswith(b"%PDF-")
    record = database.get_report(1)
    assert (record["status"], record["success"], record["failure_reason"]) == ("done", 1, None)
    assert record["exa_request_id"] == sent["response"]["request_id"]
    assert record["title"] == REQUEST["query"]
    assert record["pdf_path"] == "000001/report.pdf"
    assert json.loads(record["request_json"]) == sent["request"]
    assert json.loads(record["response_json"]) == sent["response"]


def test_records_survive_a_restart():
    with TestClient(app) as first:
        first.post("/reports", json=body())
    with TestClient(app) as second:
        assert len(second.get("/reports").json()) == 1
        assert second.get("/reports/1/pdf").status_code == 200


def test_a_missing_request_id_is_stored_as_null(client):
    response = body()["response"]
    del response["request_id"]

    assert client.post("/reports", json=body(response=response)).status_code == 201
    assert database.get_report(1)["exa_request_id"] is None


def test_find_reports(client):
    other = body()["response"] | {"request_id": "other"}
    client.post("/reports", json=body())
    client.post("/reports", json=body(response=other))
    client.post("/reports", json=body())
    request_id = body()["response"]["request_id"]

    def ids(**params):
        return [record["report_id"] for record in client.get("/reports", params=params).json()]

    assert ids() == [3, 2, 1]
    assert ids(exa_request_id=request_id) == [3, 1]
    assert ids(exa_request_id="unknown") == []
    record = client.get("/reports", params={"exa_request_id": "other"}).json()[0]
    assert record.pop("created_at").endswith("Z")
    assert record == {"report_id": 2, "exa_request_id": "other", "title": REQUEST["query"],
                      "query": REQUEST["query"], "status": "done", "success": True, "failure_reason": None}


def test_list_has_the_full_query(client):
    query = "word " * 100 + "end"
    client.post("/reports/failed-searches", json={"request": {"query": query}, "error": "e"})

    assert client.get("/reports").json()[0]["query"] == query


def test_list_limit(client):
    for number in range(3):
        client.post("/reports/failed-searches", json={"request": {"query": f"q{number}"}, "error": "e"})

    assert [record["query"] for record in client.get("/reports", params={"limit": 2}).json()] == ["q2", "q1"]
    assert len(client.get("/reports").json()) == 3
    for limit in (0, 501, "x"):
        assert client.get("/reports", params={"limit": limit}).status_code == 422


def test_full_record(client):
    sent = body()
    client.post("/reports", json=sent)
    reply = client.get("/reports/1")

    assert reply.status_code == 200
    record = reply.json()
    assert list(record) == ["id", "exa_request_id", "title", "status", "success", "failure_reason", "pdf_path",
                            "request_json", "response_json", "created_at"]
    assert record == dict(database.get_report(1))
    assert json.loads(record["response_json"]) == sent["response"]


def test_full_record_of_an_unknown_id(client):
    reply = client.get("/reports/99")

    assert (reply.status_code, reply.json()) == (404, {"detail": "report 99 does not exist"})
    assert client.get("/reports/abc").status_code == 422


def test_download(client, reports_dir):
    client.post("/reports", json=body())
    reply = client.get("/reports/1/pdf")

    assert reply.status_code == 200
    assert reply.headers["content-type"] == "application/pdf"
    assert reply.headers["content-disposition"] == 'attachment; filename="report-000001.pdf"'
    assert reply.content == (reports_dir / "000001/report.pdf").read_bytes()


def test_download_without_a_pdf(client, reports_dir):
    client.post("/reports", json=body())
    client.post("/reports", json=body(request={"query": "q"}))
    (reports_dir / "000001/report.pdf").unlink()

    for report_id, reason in [(1, "no longer on disk"), (2, "failed"), (99, "does not exist")]:
        reply = client.get(f"/reports/{report_id}/pdf")
        assert reply.status_code == 404
        assert reason in reply.json()["detail"]


def test_a_rendering_error_is_recorded(client, monkeypatch):
    def broken(_):
        raise OSError("no fonts")

    monkeypatch.setattr(main, "compose_pdf", broken)
    reply = client.post("/reports", json=body())

    assert reply.status_code == 500
    assert "report 1" in reply.json()["detail"]
    record = database.get_report(1)
    assert (record["status"], record["success"], record["failure_reason"]) == ("failed", 0, "OSError: no fonts")
    assert record["pdf_path"] is None


def test_an_existing_folder_is_not_overwritten(client, reports_dir):
    (reports_dir / "000001").mkdir()
    (reports_dir / "000001/report.pdf").write_bytes(b"old")

    assert client.post("/reports", json=body()).status_code == 500
    assert (reports_dir / "000001/report.pdf").read_bytes() == b"old"
    assert database.get_report(1)["status"] == "failed"


def test_failed_search_is_recorded_without_a_report(client, reports_dir):
    reply = client.post(
        "/reports/failed-searches", json={"request": REQUEST, "error": "Exa search failed: rate limited"}
    )

    assert reply.status_code == 201
    assert reply.json() == {"report_id": 1}
    record = database.get_report(1)
    assert (record["status"], record["success"]) == ("failed", 0)
    assert record["failure_reason"] == "Exa search failed: rate limited"
    assert (record["exa_request_id"], record["pdf_path"], record["response_json"]) == (None, None, "null")
    assert json.loads(record["request_json"]) == REQUEST
    assert [path.name for path in reports_dir.iterdir()] == ["reports.db"]
    assert client.get("/reports/1/pdf").status_code == 404
    assert client.get("/reports").json()[0]["report_id"] == 1


def assert_failed_record(reply):
    record = database.get_report(1)
    assert (record["status"], record["success"]) == ("failed", 0)
    assert record["failure_reason"] == reply.json()["detail"]
    assert json.loads(record["response_json"])  # the paid response is kept


def test_no_schema_is_unsupported(client):
    reply = client.post("/reports", json=body(request={"query": "q"}))

    assert reply.status_code == 422
    assert "outputSchema" in reply.json()["detail"]
    assert_failed_record(reply)


def test_custom_schema_gives_a_pdf(client, reports_dir):
    schema = {"type": "object", "properties": {"companies": {"type": "array", "items": {"type": "string"}}}}
    response = {"request_id": "r", "results": [], "output": {"content": {"companies": ["Acme"]}}}
    reply = client.post("/reports", json=body(request={"query": "q", "output_schema": schema}, response=response))

    assert reply.status_code == 201
    assert (reports_dir / "000001/report.pdf").read_bytes().startswith(b"%PDF-")


def test_malformed_schema_is_unsupported(client):
    reply = client.post("/reports", json=body(request={"query": "q", "output_schema": {"type": "object"}}))

    assert reply.status_code == 422
    assert "no transformation engine" in reply.json()["detail"]
    assert_failed_record(reply)


def test_missing_output_gives_422(client):
    reply = client.post("/reports", json=body(response={"request_id": "r", "results": [], "output": None}))

    assert reply.status_code == 422
    assert isinstance(reply.json()["detail"], str)
    assert_failed_record(reply)


def test_malformed_body_gives_422(client):
    reply = client.post("/reports", json={"request": {"mode": "auto"}})

    assert reply.status_code == 422
    assert isinstance(reply.json()["detail"], list)  # FastAPI's validation errors
    assert client.get("/reports").json() == []  # no record
