import httpx
import pytest

from app import report_client
from app.models import SearchRequest, SearchResponse

REQUEST = SearchRequest(query="q")
RESPONSE = SearchResponse(request_id="r1", mode="auto", results=[])


def test_returns_the_report_id(fake_report):
    assert report_client.create_report(REQUEST, RESPONSE) == (12, None)
    assert fake_report.urls == ["http://localhost:8001/reports"]


def test_report_url_is_configurable(fake_report, monkeypatch):
    monkeypatch.setenv("REPORT_URL", "http://report:8001/")
    report_client.create_report(REQUEST, RESPONSE)
    assert fake_report.urls == ["http://report:8001/reports"]


@pytest.mark.parametrize(
    ("reply", "message"),
    [
        (httpx.Response(422, json={"detail": "no outputSchema"}), "no outputSchema"),
        (httpx.Response(422, json={"detail": [{"msg": "invalid"}]}), "HTTP 422"),
        (httpx.Response(500, json={"detail": "report 3 could not be generated"}), "report 3"),
        (httpx.Response(502, text="<html>"), "HTTP 502"),
        (httpx.Response(201, text="not json"), "unexpected answer"),
        (httpx.Response(201, json={}), "unexpected answer"),
    ],
)
def test_bad_answers_become_a_message(fake_report, reply, message):
    fake_report.reply = reply
    report_id, error = report_client.create_report(REQUEST, RESPONSE)
    assert report_id is None
    assert message in error


@pytest.mark.parametrize(
    ("error", "message"),
    [(httpx.ConnectError("refused"), "unreachable"), (httpx.ReadTimeout("slow"), "within 30 s")],
)
def test_no_answer_becomes_a_message(fake_report, error, message):
    fake_report.error = error
    report_id, text = report_client.create_report(REQUEST, RESPONSE)
    assert report_id is None
    assert message in text


def test_recording_a_failed_search_never_raises(fake_report):
    fake_report.reply = httpx.Response(500, text="broken")
    report_client.record_failed_search(REQUEST, "Exa search failed: x")
    fake_report.error = httpx.ReadTimeout("slow")
    report_client.record_failed_search(REQUEST, "Exa search failed: x")
    assert [path for path, _ in fake_report.calls] == ["/reports/failed-searches"] * 2


def test_fetch_pdf_uses_the_configured_url(fake_report, monkeypatch):
    monkeypatch.setenv("REPORT_URL", "http://report:8001/")
    fake_report.reply = httpx.Response(200, content=b"%PDF", headers={"content-type": "application/pdf"})
    assert report_client.fetch_pdf(12) == (b"%PDF", "attachment")
    assert fake_report.urls == ["http://report:8001/reports/12/pdf"]


def test_request_body_leaves_out_unset_fields_and_resolves_the_schema():
    assert report_client.request_body(REQUEST) == {"query": "q", "mode": "auto"}
    body = report_client.request_body(SearchRequest(query="q", schema_name="article_key_facts"))
    assert body["schema_name"] == "article_key_facts"
    assert body["output_schema"]["type"] == "object"
