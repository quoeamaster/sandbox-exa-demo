"""Calls to the internal `report` service (PRD 007).

A report problem must never fail a search that was already paid for, so nothing here raises:
problems are logged, and `create_report` returns them as a message.
"""

import logging
import os
from typing import Any

import httpx

from app.models import SearchRequest, SearchResponse

log = logging.getLogger(__name__)

DEFAULT_REPORT_URL = "http://localhost:8001"
CREATE_TIMEOUT = 30.0  # seconds; rendering a PDF
RECORD_TIMEOUT = 5.0  # seconds; only adds a record


def create_report(req: SearchRequest, response: SearchResponse) -> tuple[int | None, str | None]:
    """Create the report of a completed search.

    :returns: (report_id, None), or (None, why there is no report).
    """
    try:
        body = {
            "request": request_body(req),
            "response": response.model_dump(mode="json", exclude={"report_id", "report_error"}),
        }
        reply = _post("/reports", body, CREATE_TIMEOUT)
        if reply.status_code == 201:
            return int(reply.json()["report_id"]), None
        error = _describe(reply)
    except httpx.TimeoutException:
        error = f"the report service did not answer within {CREATE_TIMEOUT:.0f} s"
    except httpx.RequestError:
        error = "the report service is unreachable"
    except Exception:
        log.exception("creating the report of search %s failed", response.request_id)
        return None, "unexpected answer from the report service"
    log.warning("no report for search %s: %s", response.request_id, error)
    return None, error


def record_failed_search(req: SearchRequest, error: str) -> None:
    """Record a search that failed at Exa, so these failures can be counted. No report is created."""
    try:
        body = {"request": request_body(req), "error": error}
        _post("/reports/failed-searches", body, RECORD_TIMEOUT).raise_for_status()
    except Exception:
        log.exception("could not record the failed search")


def request_body(req: SearchRequest) -> dict[str, Any]:
    """The request as `report` expects it: `output_schema` is always the full JSON schema."""
    body = req.model_dump(mode="json", exclude_none=True)
    schema = req.resolved_schema()
    if schema is not None:
        body["output_schema"] = schema
    return body


def _post(path: str, body: dict[str, Any], timeout: float) -> httpx.Response:
    base_url = (os.environ.get("REPORT_URL") or DEFAULT_REPORT_URL).rstrip("/")
    # trust_env=False: an internal call must not go through a proxy set for outside traffic.
    return httpx.post(base_url + path, json=body, timeout=timeout, trust_env=False)


def _describe(reply: httpx.Response) -> str:
    """FastAPI's `detail` if it is a readable message, else the HTTP status."""
    try:
        detail = reply.json()["detail"]
    except (ValueError, KeyError, TypeError):
        detail = None
    return detail if isinstance(detail, str) else f"the report service answered HTTP {reply.status_code}"
