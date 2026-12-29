"""search service: Exa-backed /search API, /health, and the compiled SPA."""

import os
from collections.abc import Callable
from pathlib import Path
from typing import Any

from dotenv import load_dotenv
from exa_py import Exa
from fastapi import Depends, FastAPI, HTTPException, Request, Response
from fastapi.responses import JSONResponse

from app import output_schemas, report_client
from app.exa_search import run_search
from app.models import SchemaInfo, SearchRequest, SearchResponse
from app.spa import mount_spa

# Local runs read EXA_API_KEY from the project-root .env; in Docker, compose injects it.
load_dotenv(Path(__file__).resolve().parents[2] / ".env")

app = FastAPI(title="search")


def require_exa_key() -> None:
    """Fail fast if EXA_API_KEY is not set: the service cannot search without it.

    Used as a dependency by endpoints that only make sense for a working service (e.g. /schemas).
    Only unit tests override it.

    :raises HTTPException: 503 if EXA_API_KEY is not set.
    """
    if not os.environ.get("EXA_API_KEY"):
        raise HTTPException(status_code=503, detail="EXA_API_KEY is not set")


def get_exa() -> Exa:
    """Return an Exa client, reading EXA_API_KEY from the environment.
    
    Early failure if the key is not set, so we don't waste time validating a request that will fail.

    :raises HTTPException: 503 if EXA_API_KEY is not set.
    """
    require_exa_key()
    return Exa()  # reads EXA_API_KEY from the environment


def exa_factory() -> Callable[[], Exa]:
    """Dependency returning a factory, so the client is only built after the request validated.

    Tests override this to inject a fake Exa client.
    """
    return get_exa


@app.exception_handler(report_client.ReportError)
def report_error(_: Request, exc: report_client.ReportError) -> JSONResponse:
    """What the `report` service could not deliver becomes a 404 or 502 with a readable `detail`."""
    return JSONResponse({"detail": exc.message}, status_code=exc.status_code)


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/schemas", response_model=list[SchemaInfo], dependencies=[Depends(require_exa_key)])
def schemas() -> list[SchemaInfo]:
    """List the output-schema repository (sorted by name), for the webapp's `schema_name` dropdown.

    Never calls Exa, but answers 503 when EXA_API_KEY is unset (see require_exa_key).
    """
    return [SchemaInfo.from_def(output_schemas.get(name)) for name in output_schemas.names()]


@app.post("/search", response_model=SearchResponse)
def search(req: SearchRequest, make_exa: Callable[[], Exa] = Depends(exa_factory)) -> SearchResponse:
    """Search API endpoint.

    Connects to the search service (Exa) and returns results, plus optional structured output if requested.
    A completed search gets a report; a search that fails at Exa is only recorded.

    :param req: Validated request body.
    :param make_exa: Dependency returning a factory for an Exa client. (calling exa_factory() returns a callable that returns an Exa client)
    :returns: SearchResponse with results, optional structured output, and the report id (or why there is none).
    :raises HTTPException: 502 if Exa fails.
    """
    exa = make_exa()
    try:
        response = run_search(exa, req)
    except Exception as exc:  # surface Exa errors as a gateway error
        error = f"Exa search failed: {exc}"
        report_client.record_failed_search(req, error)
        raise HTTPException(status_code=502, detail=error) from exc
    response.report_id, response.report_error = report_client.create_report(req, response)
    return response


@app.get("/reports")
def list_reports() -> list[dict[str, Any]]:
    """The latest searches for the history page, passed through from `report`. Never calls Exa."""
    return report_client.fetch_records()


@app.get("/reports/{report_id}")
def get_report(report_id: int) -> dict[str, Any]:
    """Everything stored about one search, passed through from `report`. Never calls Exa."""
    return report_client.fetch_record(report_id)


@app.get("/reports/{report_id}/pdf", response_class=Response)
def download_report(report_id: int) -> Response:
    """Pass a report's PDF through from the internal `report` service. Never calls Exa."""
    pdf, disposition = report_client.fetch_pdf(report_id)
    return Response(pdf, media_type="application/pdf", headers={"Content-Disposition": disposition})


# Serve the built SPA last so API routes win (clean-URL routes fall back to index.html).
# Skipped if the build doesn't exist yet.
mount_spa(app, Path(os.environ.get("STATIC_DIR", "/app/static")))
