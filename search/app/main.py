"""search service: Exa-backed /search API, /health, and the compiled SPA."""

import os
from collections.abc import Callable
from pathlib import Path

from dotenv import load_dotenv
from exa_py import Exa
from fastapi import Depends, FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles

from app.exa_search import run_search
from app.models import SearchRequest, SearchResponse

# Local runs read EXA_API_KEY from the project-root .env; in Docker, compose injects it.
load_dotenv(Path(__file__).resolve().parents[2] / ".env")

app = FastAPI(title="search")


def get_exa() -> Exa:
    """Return an Exa client, reading EXA_API_KEY from the environment.
    
    Early failure if the key is not set, so we don't waste time validating a request that will fail.

    :raises HTTPException: 503 if EXA_API_KEY is not set.
    """
    if not os.environ.get("EXA_API_KEY"):
        raise HTTPException(status_code=503, detail="EXA_API_KEY is not set")
    return Exa()  # reads EXA_API_KEY from the environment


def exa_factory() -> Callable[[], Exa]:
    """Dependency returning a factory, so the client is only built after the request validated.

    Tests override this to inject a fake Exa client.
    """
    return get_exa


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.post("/search", response_model=SearchResponse)
def search(req: SearchRequest, make_exa: Callable[[], Exa] = Depends(exa_factory)) -> SearchResponse:
    """Search API endpoint.

    Connects to the search service (Exa) and returns results, plus optional structured output if requested.
    
    :param req: Validated request body.
    :param make_exa: Dependency returning a factory for an Exa client. (calling exa_factory() returns a callable that returns an Exa client)
    :returns: SearchResponse with results and optional structured output.
    :raises HTTPException: 502 if Exa fails.
    """
    exa = make_exa()
    try:
        return run_search(exa, req)
    except Exception as exc:  # surface Exa errors as a gateway error
        raise HTTPException(status_code=502, detail=f"Exa search failed: {exc}") from exc


# Serve the built SPA last so API routes win. Skipped if the build doesn't exist yet.
_static = Path(os.environ.get("STATIC_DIR", "/app/static"))
if _static.is_dir():
    app.mount("/", StaticFiles(directory=_static, html=True), name="static")
