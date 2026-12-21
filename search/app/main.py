"""search service: Exa-backed /search API, /health, and the compiled SPA."""

import os
from pathlib import Path

from dotenv import load_dotenv
from exa_py import Exa
from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

# Local runs read EXA_API_KEY from the project-root .env; in Docker, compose injects it.
load_dotenv(Path(__file__).resolve().parents[2] / ".env")

app = FastAPI(title="search")


def get_exa() -> Exa:
    if not os.environ.get("EXA_API_KEY"):
        raise HTTPException(status_code=503, detail="EXA_API_KEY is not set")
    return Exa()  # reads EXA_API_KEY from the environment


class SearchRequest(BaseModel):
    query: str = Field(min_length=1, max_length=2000)


class SearchResult(BaseModel):
    title: str | None
    url: str
    published_date: str | None
    author: str | None
    highlights: list[str]


class SearchResponse(BaseModel):
    request_id: str | None
    results: list[SearchResult]


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.post("/search", response_model=SearchResponse)
def search(req: SearchRequest) -> SearchResponse:
    exa = get_exa()
    # Exa's recommended request: query + auto + highlights, nothing else.
    try:
        res = exa.search(req.query, type="auto", contents={"highlights": True})
    except Exception as exc:  # surface Exa errors as a gateway error
        raise HTTPException(status_code=502, detail=f"Exa search failed: {exc}") from exc
    return SearchResponse(
        request_id=getattr(res, "request_id", None),
        results=[
            SearchResult(
                title=r.title,
                url=r.url,
                published_date=r.published_date,
                author=r.author,
                highlights=r.highlights or [],
            )
            for r in res.results
        ],
    )


# Serve the built SPA last so API routes win. Skipped if the build doesn't exist yet.
_static = Path(os.environ.get("STATIC_DIR", "/app/static"))
if _static.is_dir():
    app.mount("/", StaticFiles(directory=_static, html=True), name="static")
