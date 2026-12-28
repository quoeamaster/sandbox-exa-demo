"""Request / response models of the search API, with mode-aware validation.

Validation runs before any Exa call: an invalid request returns 422 and never reaches Exa.
"""

from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app import output_schemas

# `mode` is Exa's search `type`, renamed in our API. Only these two are supported for now.
Mode = Literal["auto", "deep"]

QueryText = Annotated[str, Field(min_length=1, max_length=2000)]


class SearchRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")  # unknown fields (e.g. other Exa options) -> 422

    query: QueryText
    mode: Mode = Field(
        default="auto",
        description='Exa search `type` (sent to Exa as `type`). Supported: "auto", "deep".',
    )
    objective: str | None = Field(default=None, min_length=1, max_length=4096)
    system_prompt: str | None = Field(default=None, min_length=1, max_length=4096)
    output_schema: str | dict[str, Any] | None = Field(
        default=None,
        description='Plain-text description (sent as {"type": "text", "description": ...}) '
        "or a JSON schema object.",
    )
    schema_name: str | None = Field(
        default=None, description="Name of a schema in the output-schema repository."
    )
    additional_queries: list[QueryText] | None = Field(
        default=None, min_length=1, max_length=5, description='"deep" mode only.'
    )

    @field_validator("output_schema")
    @classmethod
    def _normalize_output_schema(cls, value: str | dict[str, Any] | None) -> dict[str, Any] | None:
        if value is None:
            return None
        if isinstance(value, str):
            if not value.strip():
                raise ValueError("output_schema text must not be empty")
            value = {"type": "text", "description": value}
        output_schemas.validate_output_schema(value)
        return value

    @field_validator("schema_name")
    @classmethod
    def _known_schema_name(cls, value: str | None) -> str | None:
        if value is not None:
            try:
                output_schemas.get(value)
            except KeyError as exc:
                raise ValueError(exc.args[0]) from None
        return value

    @model_validator(mode="after")
    def _mode_rules(self) -> "SearchRequest":
        if self.additional_queries is not None and self.mode != "deep":
            raise ValueError('additional_queries is only allowed with mode "deep"')
        if self.output_schema is not None and self.schema_name is not None:
            raise ValueError("send either output_schema or schema_name, not both")
        if self.system_prompt is not None and self.resolved_schema() is None:
            raise ValueError("system_prompt is only allowed together with output_schema or schema_name")
        return self

    def resolved_schema(self) -> dict[str, Any] | None:
        """The outputSchema to send to Exa: inline, from the repository, or None."""
        if self.schema_name is not None:
            return output_schemas.get(self.schema_name).schema
        return self.output_schema  # type: ignore[return-value]  # normalized to a dict above


class SearchResult(BaseModel):
    title: str | None
    url: str
    published_date: str | None
    author: str | None
    highlights: list[str]


class OutputCitation(BaseModel):
    url: str
    title: str | None = None


class OutputGrounding(BaseModel):
    field: str
    citations: list[OutputCitation]
    confidence: str | None = None


class SearchOutput(BaseModel):
    """Exa's synthesized output for the whole request (only when a schema was sent)."""

    content: str | dict[str, Any]
    grounding: list[OutputGrounding] = []


class SearchResponse(BaseModel):
    request_id: str | None
    mode: Mode
    results: list[SearchResult]
    output: SearchOutput | None = None
    extracted: dict[str, Any] | None = None
    # Set after the search, by the call to the report service: one of the two is always null.
    report_id: int | None = None
    report_error: str | None = None


class SchemaInfo(BaseModel):
    """One entry of `GET /schemas`: a schema of the repository, as the webapp shows it."""

    name: str
    description: str
    recommended_mode: Mode
    # `schema` is a reserved word in Pydantic, so we use `schema_` internally and serialize as `schema` 
    # (external reference is still `schema` based on the alias).
    schema_: dict[str, Any] = Field(alias="schema", serialization_alias="schema")
    has_extractor: bool

    model_config = ConfigDict(populate_by_name=True)

    @classmethod
    def from_def(cls, definition: output_schemas.OutputSchemaDef) -> "SchemaInfo":
        return cls(
            name=definition.name,
            description=definition.description,
            recommended_mode=definition.recommended_mode,
            schema=definition.schema,
            has_extractor=definition.extractor is not None,
        )
