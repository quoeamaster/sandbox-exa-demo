"""Build a `Report` from an Exa request + response: pick the engine by schema, add the common parts."""

import re
from datetime import datetime

from app import engines
from app.models import (
    ExaRequest,
    ExaResponse,
    MissingOutputError,
    Report,
    UnsupportedSchemaError,
)

# Public API exported by `from module import *`
__all__ = ["MissingOutputError", "UnsupportedSchemaError", "build_report", "make_title"]

MAX_TITLE_LENGTH = 80


def make_title(query: str) -> str:
    """The query with whitespace collapsed; over 80 characters it is cut at a word and ends with `…`."""
    text = re.sub(r"\s+", " ", query).strip()
    if len(text) <= MAX_TITLE_LENGTH:
        return text
    cut = text[: MAX_TITLE_LENGTH - 1]
    if " " in cut:
        cut = cut[: cut.rindex(" ")]
    return cut.rstrip(" ,;:.-") + "…"


def build_report(request: ExaRequest, response: ExaResponse, generated_at: datetime) -> Report:
    """Raises UnsupportedSchemaError if no engine supports the schema, MissingOutputError if the
    response has no usable output."""
    if request.output_schema is None:
        raise UnsupportedSchemaError("the request has no outputSchema")
    engine = engines.find_engine(request.output_schema)
    if engine is None:
        raise UnsupportedSchemaError(
            f"no transformation engine supports this outputSchema; known: {', '.join(engines.names())}"
        )
    return Report(
        title=make_title(request.query),
        generated_at=generated_at,
        request=request,
        # [core] The engine transforms the Exa response into a ReportContent, which is stored in the report.
        content=engine.transform(request, response),
        raw_response=response.model_dump(mode="json", exclude={"extracted"}),
    )
