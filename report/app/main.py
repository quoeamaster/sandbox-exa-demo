"""report service: turns an Exa response into a PDF. Internal only (called by search)."""

from datetime import UTC, datetime

from fastapi import FastAPI, HTTPException, Response
from pydantic import BaseModel

from app.compose import compose_pdf
from app.models import ExaRequest, ExaResponse
from app.transform import MissingOutputError, UnsupportedSchemaError, build_report

app = FastAPI(title="report")


class ReportInput(BaseModel):
    """Body of `POST /reports`: the search request as sent, and the `POST /search` response unchanged."""

    request: ExaRequest
    response: ExaResponse


@app.get("/health")
def health() -> dict[str, str]:
    """Report that the service is up."""
    return {"status": "ok"}


# A plain `def`: rendering is CPU-bound, so FastAPI runs it in a worker thread.
@app.post("/reports", response_class=Response, responses={200: {"content": {"application/pdf": {}}}})
def create_report(body: ReportInput) -> Response:
    """Render the report as PDF. Nothing is stored yet (PRD 005d adds storage and a report id)."""
    try:
        report = build_report(body.request, body.response, datetime.now(UTC))
    except (UnsupportedSchemaError, MissingOutputError) as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    return Response(
        content=compose_pdf(report),
        media_type="application/pdf",
        headers={"Content-Disposition": 'attachment; filename="report.pdf"'},
    )
