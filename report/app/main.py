"""report service: turns an Exa response into a PDF and keeps it, and stores the saved output schemas.

Internal only (called by search).
"""

import json
import logging
import sqlite3
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from typing import Annotated, Any, Literal

from fastapi import FastAPI, HTTPException, Path, Query
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from app import database, storage
from app.compose import compose_pdf
from app.models import ExaRequest, ExaResponse
from app.transform import MissingOutputError, UnsupportedSchemaError, build_report, make_title

logger = logging.getLogger(__name__)

MAX_ID = 2**63 - 1  # SQLite's largest integer
ReportId = Annotated[int, Path(le=MAX_ID)]
SchemaId = Annotated[int, Path(le=MAX_ID)]


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    """Create the database before the first request; the service does not start without it."""
    database.create_database()
    yield


app = FastAPI(title="report", lifespan=lifespan)


class ReportInput(BaseModel):
    """Body of `POST /reports`: the search request as sent, and the `POST /search` response unchanged."""

    request: ExaRequest
    response: ExaResponse


class FailedSearch(BaseModel):
    """Body of `POST /reports/failed-searches`: the search request as sent, and Exa's error."""

    request: ExaRequest
    error: str


class CreatedReport(BaseModel):
    report_id: int


class ReportRecord(BaseModel):
    """One report in the list of `GET /reports`."""

    report_id: int
    exa_request_id: str | None
    title: str
    query: str
    status: Literal["pending", "done", "failed"]
    success: bool
    failure_reason: str | None
    created_at: str


class SchemaInput(BaseModel):
    """Body of `POST /schemas` and `PUT /schemas/{id}`. `search` has already checked the values."""

    name: str
    description: str
    recommended_mode: Literal["auto", "deep"]
    schema_: dict[str, Any] = Field(alias="schema")

    def columns(self) -> dict[str, str]:
        """The values as stored. The field order of the schema is kept: it sets the order in the report."""
        return {
            "name": self.name,
            "description": self.description,
            "recommended_mode": self.recommended_mode,
            "schema_json": json.dumps(self.schema_, ensure_ascii=False),
        }


@app.get("/health")
def health() -> dict[str, str]:
    """Report that the service is up."""
    return {"status": "ok"}


# A plain `def`: rendering is CPU-bound, so FastAPI runs it in a worker thread.
@app.post("/reports", status_code=201)
def create_report(body: ReportInput) -> CreatedReport:
    """Render the report as PDF, save it, and return its id.

    The record is inserted first: it gives the id, and it keeps the (paid) Exa response if anything fails.
    """
    now = datetime.now(UTC)
    report_id = database.insert_report(
        exa_request_id=body.response.request_id,
        title=make_title(body.request.query),
        request_json=body.request.model_dump_json(exclude_unset=True),
        response_json=body.response.model_dump_json(exclude_unset=True),
        created_at=now,
    )
    try:
        pdf = compose_pdf(build_report(body.request, body.response, now))
        database.mark_done(report_id, storage.save_pdf(report_id, pdf))
    except (UnsupportedSchemaError, MissingOutputError) as error:
        database.mark_failed(report_id, str(error))
        raise HTTPException(status_code=422, detail=str(error)) from error
    except Exception as error:
        logger.exception("report %s failed", report_id)
        database.mark_failed(report_id, f"{type(error).__name__}: {error}")
        raise HTTPException(status_code=500, detail=f"report {report_id} could not be generated") from error
    return CreatedReport(report_id=report_id)


@app.post("/reports/failed-searches", status_code=201)
def record_failed_search(body: FailedSearch) -> CreatedReport:
    """Record a search that failed at Exa. No report is built and no file is written."""
    report_id = database.insert_failed_search(
        title=make_title(body.request.query),
        request_json=body.request.model_dump_json(exclude_unset=True),
        reason=body.error,
        created_at=datetime.now(UTC),
    )
    return CreatedReport(report_id=report_id)


@app.get("/reports")
def list_reports(
    exa_request_id: str | None = None, limit: Annotated[int | None, Query(ge=1, le=500)] = None
) -> list[ReportRecord]:
    """The reports of one search, or all reports; newest first, failed ones included."""
    rows = database.find_reports(exa_request_id, limit)
    return [ReportRecord(report_id=row["id"], **row) for row in map(dict, rows)]


@app.get("/reports/{report_id}")
def get_report(report_id: ReportId) -> dict[str, Any]:
    """The full record: every database column, as stored (the JSON columns are strings)."""
    record = database.get_report(report_id)
    if record is None:
        raise HTTPException(status_code=404, detail=f"report {report_id} does not exist")
    return dict(record)


@app.get("/reports/{report_id}/pdf", response_class=FileResponse)
def download_report(report_id: ReportId) -> FileResponse:
    """Download a report's PDF."""
    record = database.get_report(report_id)
    if record is None:
        raise HTTPException(status_code=404, detail=f"report {report_id} does not exist")
    if not record["success"]:
        raise HTTPException(status_code=404, detail=f"report {report_id} has no PDF: it is {record['status']}")
    path = storage.find_pdf(record["pdf_path"])
    if path is None:
        raise HTTPException(status_code=404, detail=f"the PDF of report {report_id} is no longer on disk")
    return FileResponse(
        path, media_type="application/pdf", filename=f"report-{storage.folder_name(report_id)}.pdf"
    )


@app.post("/schemas", status_code=201)
def create_schema(body: SchemaInput) -> dict[str, Any]:
    """Save an output schema and return it with its new id."""
    return _saved_schema(database.insert_schema(**body.columns(), created_at=datetime.now(UTC)))


@app.get("/schemas")
def list_schemas() -> list[dict[str, Any]]:
    """The saved output schemas, newest first."""
    return [_schema_entry(row) for row in database.find_schemas()]


@app.get("/schemas/{schema_id}")
def get_schema(schema_id: SchemaId) -> dict[str, Any]:
    """One saved output schema."""
    return _saved_schema(schema_id)


@app.put("/schemas/{schema_id}")
def update_schema(schema_id: SchemaId, body: SchemaInput) -> dict[str, Any]:
    """Replace a saved schema under the same id. Past reports keep the schema they were made with."""
    if not database.update_schema(schema_id, **body.columns(), updated_at=datetime.now(UTC)):
        raise _unknown_schema(schema_id)
    return _saved_schema(schema_id)


@app.delete("/schemas/{schema_id}", status_code=204)
def delete_schema(schema_id: SchemaId) -> None:
    """Soft delete: the schema is no longer listed or usable, but its row stays."""
    if not database.delete_schema(schema_id, datetime.now(UTC)):
        raise _unknown_schema(schema_id)


def _saved_schema(schema_id: int) -> dict[str, Any]:
    row = database.get_schema(schema_id)
    if row is None:
        raise _unknown_schema(schema_id)
    return _schema_entry(row)


def _schema_entry(row: sqlite3.Row) -> dict[str, Any]:
    return {
        "id": row["id"],
        "name": row["name"],
        "description": row["description"],
        "recommended_mode": row["recommended_mode"],
        "schema": json.loads(row["schema_json"]),
        "created_at": row["created_at"],
        "updated_at": row["updated_at"],
    }


def _unknown_schema(schema_id: int) -> HTTPException:
    return HTTPException(status_code=404, detail=f"output schema {schema_id} does not exist")
