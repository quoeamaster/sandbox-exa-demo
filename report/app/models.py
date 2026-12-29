"""Input models (Exa request + response), the report model, and the transformation errors.

The input models mirror `search`'s `SearchRequest` / `SearchResponse`. Response models keep unknown
fields (`extra="allow"`), so the raw-response appendix shows everything Exa sent.
"""

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict

# ---- input -----------------------------------------------------------------------------------


class ExaRequest(BaseModel):
    """The search request as `search` sent it. `output_schema` is always the full JSON schema."""

    query: str
    mode: str = "auto"
    objective: str | None = None
    system_prompt: str | None = None
    additional_queries: list[str] | None = None
    schema_id: int | None = None  # only for a saved schema; `schema_name` is then its name
    schema_name: str | None = None
    output_schema: dict[str, Any] | None = None


class ExaResult(BaseModel):
    model_config = ConfigDict(extra="allow")

    url: str
    title: str | None = None


class ExaCitation(BaseModel):
    model_config = ConfigDict(extra="allow")

    url: str
    title: str | None = None


class ExaGrounding(BaseModel):
    model_config = ConfigDict(extra="allow")

    field: str
    citations: list[ExaCitation] = []
    confidence: str | None = None


class ExaOutput(BaseModel):
    model_config = ConfigDict(extra="allow")

    content: str | dict[str, Any]
    grounding: list[ExaGrounding] = []


class ExaResponse(BaseModel):
    """The body of `POST /search`, unchanged."""

    model_config = ConfigDict(extra="allow")

    request_id: str | None = None
    mode: str | None = None
    results: list[ExaResult] = []
    output: ExaOutput | None = None
    extracted: dict[str, Any] | None = None


# ---- report model ----------------------------------------------------------------------------


class Source(BaseModel):
    number: int
    title: str
    url: str


class Finding(BaseModel):
    text: str
    source: int


class Figure(BaseModel):
    text: str
    source: int


class Entry(BaseModel):
    """One line of a value in a generic section: either a text, or the number of a source."""

    text: str | None = None
    source: int | None = None


Value = list[Entry]  # more than one entry for a list; empty if the value is missing


class LabelledValue(BaseModel):
    label: str
    value: Value


class FieldsSection(BaseModel):
    kind: Literal["fields"] = "fields"
    title: str
    rows: list[LabelledValue]


class ListSection(BaseModel):
    kind: Literal["list"] = "list"
    title: str
    entries: list[Entry]


class TableSection(BaseModel):
    kind: Literal["table"] = "table"
    title: str
    columns: list[str]
    rows: list[list[Value]]


class BlocksSection(BaseModel):
    """A list of objects with too many fields for a table: each item is a block of labelled values."""

    kind: Literal["blocks"] = "blocks"
    title: str
    blocks: list[list[LabelledValue]]


Section = FieldsSection | ListSection | TableSection | BlocksSection


class ReportContent(BaseModel):
    """What an engine produces: the schema-specific part of a report.

    `sections` comes from the generic engine; `findings` and `figures` from the `article_key_facts` engine.
    """

    summary: str | None = None
    findings: list[Finding] = []
    omitted_findings: int = 0
    figures: list[Figure] = []
    sections: list[Section] = []
    sources: list[Source] = []


class Report(BaseModel):
    """Everything 005c needs to render a PDF, independent of the schema."""

    title: str
    generated_at: datetime
    request: ExaRequest
    content: ReportContent
    raw_response: dict[str, Any]


# ---- errors ----------------------------------------------------------------------------------


class UnsupportedSchemaError(ValueError):
    """The request has no outputSchema, or no registered engine supports it."""


class MissingOutputError(ValueError):
    """The response has no `output`, or its content is not in the schema's shape."""
