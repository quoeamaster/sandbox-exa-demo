"""Calls to the internal `report` service (PRD 007, PRD 008, PRD 010, PRD 011b).

A report problem must never fail a search that was already paid for, so the calls made during a search
never raise: problems are logged, and `create_report` returns them as a message.
The other functions, which the user asks for separately or before the search, raise `ReportError`.
"""

import logging
import os
from typing import Any

import httpx
from pydantic import ValidationError

from app.models import MAX_SCHEMA_ID, SchemaInfo, SchemaInput, SearchRequest, SearchResponse

log = logging.getLogger(__name__)

DEFAULT_REPORT_URL = "http://localhost:8001"
CREATE_TIMEOUT = 30.0  # seconds; rendering a PDF
RECORD_TIMEOUT = 5.0  # seconds; only adds a record
FETCH_TIMEOUT = 10.0  # seconds; only reads a file or records, or changes a saved schema
HISTORY_LIMIT = 100  # records in the history list


class ReportError(Exception):
    """Something could not be fetched or changed: the HTTP status to answer with, and a readable reason."""

    def __init__(self, status_code: int, message: str) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.message = message


def create_report(req: SearchRequest, response: SearchResponse) -> tuple[int | None, str | None]:
    """Create the report of a completed search.

    :returns: (report_id, None), or (None, why there is no report).
    """
    try:
        body = {
            "request": request_body(req),
            "response": response.model_dump(mode="json", exclude={"report_id", "report_error"}),
        }
        reply = _send("POST", "/reports", CREATE_TIMEOUT, body)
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
        _send("POST", "/reports/failed-searches", RECORD_TIMEOUT, body).raise_for_status()
    except Exception:
        log.exception("could not record the failed search")


def fetch_pdf(report_id: int) -> tuple[bytes, str]:
    """Fetch the PDF of a report.

    :returns: (the PDF, its `Content-Disposition` header, which holds the file name).
    :raises ReportError: 404 if there is no such PDF, 502 if `report` gives no usable answer.
    """
    reply = _call("GET", f"/reports/{report_id}/pdf")
    if reply.headers.get("content-type") != "application/pdf":
        raise _unexpected(reply)
    return reply.content, reply.headers.get("content-disposition", "attachment")


def fetch_records() -> list[dict[str, Any]]:
    """Fetch the latest searches, newest first, without their stored request and response.

    :raises ReportError: 502 if `report` gives no usable answer.
    """
    return _json(_call("GET", f"/reports?limit={HISTORY_LIMIT}"), list)


def fetch_record(report_id: int) -> dict[str, Any]:
    """Fetch everything stored about one search.

    :raises ReportError: 404 if the id is unknown, 502 if `report` gives no usable answer.
    """
    return _json(_call("GET", f"/reports/{report_id}"), dict)


def fetch_schemas() -> list[SchemaInfo]:
    """Fetch the saved output schemas, newest first.

    :raises ReportError: 502 if `report` gives no usable answer.
    """
    reply = _call("GET", "/schemas")
    return [_schema_info(entry, reply) for entry in _json(reply, list)]


def fetch_schema(schema_id: int) -> SchemaInfo:
    """Fetch one saved output schema.

    :raises ReportError: 404 if the id is unknown or deleted, 502 if `report` gives no usable answer.
    """
    reply = _call("GET", _schema_path(schema_id))
    return _schema_info(_json(reply, dict), reply)


def create_schema(schema: SchemaInput) -> SchemaInfo:
    """Save a checked output schema; the answer holds its new id.

    :raises ReportError: 502 if `report` does not confirm it.
    """
    reply = _call("POST", "/schemas", schema.model_dump(by_alias=True), expected_status=201)
    return _schema_info(_json(reply, dict), reply)


def update_schema(schema_id: int, schema: SchemaInput) -> SchemaInfo:
    """Replace a saved output schema under the same id.

    :raises ReportError: 404 if the id is unknown or deleted, 502 if `report` does not confirm it.
    """
    reply = _call("PUT", _schema_path(schema_id), schema.model_dump(by_alias=True))
    return _schema_info(_json(reply, dict), reply)


def delete_schema(schema_id: int) -> None:
    """Soft-delete a saved output schema.

    :raises ReportError: 404 if the id is unknown or deleted, 502 if `report` does not confirm it.
    """
    _call("DELETE", _schema_path(schema_id), expected_status=204)


def request_body(req: SearchRequest) -> dict[str, Any]:
    """The request as `report` expects it: `output_schema` is always the full JSON schema."""
    body = req.model_dump(mode="json", exclude_none=True)
    schema = req.resolved_schema()
    if schema is not None:
        body["output_schema"] = schema
    if req.saved_schema_name is not None:
        body["schema_name"] = req.saved_schema_name
    return body


def _base_url() -> str:
    return (os.environ.get("REPORT_URL") or DEFAULT_REPORT_URL).rstrip("/")


def _send(method: str, path: str, timeout: float, body: dict[str, Any] | None = None) -> httpx.Response:
    # trust_env=False: an internal call must not go through a proxy set for outside traffic.
    return httpx.request(method, _base_url() + path, json=body, timeout=timeout, trust_env=False)


def _call(
    method: str, path: str, body: dict[str, Any] | None = None, expected_status: int = 200
) -> httpx.Response:
    """Call `report`; only the expected status is returned, anything else raises `ReportError`."""
    try:
        reply = _send(method, path, FETCH_TIMEOUT, body)
    except httpx.TimeoutException as exc:
        error, cause = ReportError(502, f"the report service did not answer within {FETCH_TIMEOUT:.0f} s"), exc
    except httpx.RequestError as exc:
        error, cause = ReportError(502, "the report service is unreachable"), exc
    else:
        if reply.status_code == expected_status:
            return reply
        error, cause = ReportError(404 if reply.status_code == 404 else 502, _describe(reply)), None
    log.warning("%s %s at the report service failed: %s", method, path, error.message)
    raise error from cause


def _json(reply: httpx.Response, expected: type) -> Any:
    """The JSON body of a reply, which must be of the `expected` type (list or dict)."""
    try:
        body = reply.json()
    except ValueError:
        body = None
    if not isinstance(body, expected):
        raise _unexpected(reply)
    return body


def _schema_path(schema_id: int) -> str:
    """An id that SQLite cannot hold is unknown, not a failure of `report`."""
    if not 1 <= schema_id <= MAX_SCHEMA_ID:
        raise ReportError(404, f"output schema {schema_id} does not exist")
    return f"/schemas/{schema_id}"


def _schema_info(entry: Any, reply: httpx.Response) -> SchemaInfo:
    try:
        return SchemaInfo.model_validate(entry)
    except ValidationError:
        raise _unexpected(reply) from None


def _unexpected(reply: httpx.Response) -> ReportError:
    log.warning(
        "unexpected answer from the report service to %s %s", reply.request.method, reply.request.url.path
    )
    return ReportError(502, "unexpected answer from the report service")


def _describe(reply: httpx.Response) -> str:
    """FastAPI's `detail` if it is a readable message, else the HTTP status."""
    try:
        detail = reply.json()["detail"]
    except (ValueError, KeyError, TypeError):
        detail = None
    return detail if isinstance(detail, str) else f"the report service answered HTTP {reply.status_code}"
