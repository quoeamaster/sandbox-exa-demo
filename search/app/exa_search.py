"""Turn a validated SearchRequest into one Exa search call, and map Exa's reply back."""

import dataclasses
import logging
from typing import Any

from app import output_schemas
from app.models import SearchOutput, SearchRequest, SearchResponse, SearchResult

log = logging.getLogger(__name__)


def build_exa_kwargs(req: SearchRequest) -> dict[str, Any]:
    """Exa's recommended request (query + type + highlights) plus only the options the client sent."""
    kwargs: dict[str, Any] = {"type": req.mode, "contents": {"highlights": True}}
    if req.objective is not None:
        kwargs["objective"] = req.objective
    if req.system_prompt is not None:
        kwargs["system_prompt"] = req.system_prompt
    schema = req.resolved_schema()
    if schema is not None:
        kwargs["output_schema"] = schema
    if req.additional_queries is not None:
        kwargs["additional_queries"] = req.additional_queries
    return kwargs


def run_search(exa: Any, req: SearchRequest) -> SearchResponse:
    """Call Exa (exa_py.Exa or a stand-in with the same `search` method) and map the response."""
    res = exa.search(req.query, **build_exa_kwargs(req))
    output = _map_output(getattr(res, "output", None))
    return SearchResponse(
        request_id=getattr(res, "request_id", None),
        mode=req.mode,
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
        output=output,
        extracted=_extract(req, output),
    )

def _map_output(raw: Any) -> SearchOutput | None:
    """convert raw Exa output to a SearchOutput. 
    
    Involved a transformation from dataclass to dict, then dict to pydantic model.

    :param raw: Raw output from Exa.
    :returns: SearchOutput instance (transformed from the raw output).
    """
    if raw is None:
        return None
    if dataclasses.is_dataclass(raw):
        raw = dataclasses.asdict(raw)
    return SearchOutput.model_validate(raw)


def _extract(req: SearchRequest, output: SearchOutput | None) -> dict[str, Any] | None:
    if req.schema_name is None or output is None:
        return None
    extractor = output_schemas.get(req.schema_name).extractor
    if extractor is None:
        return None
    try:
        return extractor(output.content)
    except Exception:  # a bad extractor must not fail a search that Exa already answered
        log.exception("extractor for schema %s failed", req.schema_name)
        return None
