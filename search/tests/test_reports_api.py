"""Tests of the PDF download and the search history, with the report service mocked (see conftest)."""

import httpx
import pytest

PDF = b"%PDF-1.7 \x00\xff fake"
DISPOSITION = 'attachment; filename="report-000012.pdf"'
PATHS = ["/reports", "/reports/12", "/reports/12/pdf"]


def test_passes_the_pdf_through_without_an_exa_key(client, fake_report, fake_exa, monkeypatch):
    monkeypatch.delenv("EXA_API_KEY", raising=False)
    fake_report.reply = httpx.Response(
        200, content=PDF, headers={"content-type": "application/pdf", "content-disposition": DISPOSITION}
    )
    res = client.get("/reports/12/pdf")
    assert res.status_code == 200
    assert res.content == PDF
    assert res.headers["content-type"] == "application/pdf"
    assert res.headers["content-disposition"] == DISPOSITION
    assert fake_report.calls == [("/reports/12/pdf", None)]
    assert fake_exa.calls == []


@pytest.mark.parametrize(
    ("path", "asked", "data"),
    [
        ("/reports", "/reports?limit=100", [{"report_id": 12, "query": "q", "success": True}]),
        ("/reports/12", "/reports/12", {"id": 12, "request_json": "{}", "pdf_path": None}),
    ],
)
def test_passes_the_records_through_without_an_exa_key(client, fake_report, fake_exa, monkeypatch, path, asked, data):
    monkeypatch.delenv("EXA_API_KEY", raising=False)
    fake_report.reply = httpx.Response(200, json=data)
    res = client.get(path)
    assert (res.status_code, res.json()) == (200, data)
    assert fake_report.urls == [f"http://localhost:8001{asked}"]
    assert fake_exa.calls == []


@pytest.mark.parametrize("path", PATHS)
@pytest.mark.parametrize(
    ("reply", "status", "message"),
    [
        (httpx.Response(404, json={"detail": "report 12 does not exist"}), 404, "report 12 does not exist"),
        (httpx.Response(500, text="Internal Server Error"), 502, "the report service answered HTTP 500"),
        (httpx.Response(200, text="<html>"), 502, "unexpected answer from the report service"),
    ],
)
def test_bad_answers_become_an_error(client, fake_report, path, reply, status, message):
    fake_report.reply = reply
    res = client.get(path)
    assert (res.status_code, res.json()) == (status, {"detail": message})


@pytest.mark.parametrize("path", PATHS)
@pytest.mark.parametrize(
    ("error", "message"),
    [
        (httpx.ConnectError("refused"), "the report service is unreachable"),
        (httpx.ReadTimeout("slow"), "the report service did not answer within 10 s"),
    ],
)
def test_no_answer_becomes_a_502(client, fake_report, path, error, message):
    fake_report.error = error
    res = client.get(path)
    assert (res.status_code, res.json()) == (502, {"detail": message})


def test_an_invalid_id_never_reaches_the_report_service(client, fake_report):
    assert client.get("/reports/abc/pdf").status_code == 422
    assert client.get("/reports/abc").status_code == 422
    assert fake_report.calls == []
