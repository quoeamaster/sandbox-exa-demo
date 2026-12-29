"""Request / response models of the search API, with mode-aware validation.

Validation runs before any Exa call: an invalid request returns 422 and never reaches Exa.
"""

from typing import Annotated, Any, Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    PrivateAttr,
    StringConstraints,
    field_validator,
    model_validator,
)

from app import output_schemas

# `mode` is Exa's search `type`, renamed in our API. Only these two are supported for now.
Mode = Literal["auto", "deep"]

QueryText = Annotated[str, Field(min_length=1, max_length=2000)]


MAX_SCHEMA_ID = 2**63 - 1  # SQLite's largest integer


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
        default=None, description="Name of a built-in schema in the output-schema repository."
    )
    schema_id: int | None = Field(
        default=None, strict=True, ge=1, le=MAX_SCHEMA_ID, description="Number of a saved schema."
    )
    additional_queries: list[QueryText] | None = Field(
        default=None, min_length=1, max_length=5, description='"deep" mode only.'
    )
    # The schema behind `schema_id`, set by `use_saved_schema` once it is fetched.
    _saved_schema: "SchemaInfo | None" = PrivateAttr(default=None)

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
        schemas_sent = sum(
            value is not None for value in (self.output_schema, self.schema_name, self.schema_id)
        )
        if schemas_sent > 1:
            raise ValueError("send only one of output_schema, schema_name and schema_id")
        if self.system_prompt is not None and not schemas_sent:
            raise ValueError(
                "system_prompt is only allowed together with output_schema, schema_name or schema_id"
            )
        return self

    def use_saved_schema(self, saved: "SchemaInfo") -> None:
        """Set the schema that `schema_id` refers to. Needed before `resolved_schema()`."""
        self._saved_schema = saved

    @property
    def saved_schema_name(self) -> str | None:
        """Kept apart from `schema_name`, which would select the extractor of a built-in schema."""
        return self._saved_schema.name if self._saved_schema else None

    def resolved_schema(self) -> dict[str, Any] | None:
        """The outputSchema to send to Exa: inline, from the repository, saved, or None."""
        if self.schema_id is not None:
            if self._saved_schema is None:  # never search, and pay, without the schema asked for
                raise RuntimeError(f"saved schema {self.schema_id} was not fetched")
            return self._saved_schema.schema_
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


def _trimmed(max_length: int) -> StringConstraints:
    """Text that is not blank; spaces around it are removed."""
    return StringConstraints(strip_whitespace=True, min_length=1, max_length=max_length)


class SchemaInput(BaseModel):
    """Body of `POST /schemas` and `PUT /schemas/{id}`.

    The endpoints check `schema` with `output_schemas.validate_for_saving`.
    """

    model_config = ConfigDict(extra="forbid")

    name: Annotated[str, _trimmed(64)]
    description: Annotated[str, _trimmed(200)]
    recommended_mode: Mode = "auto"
    schema_: dict[str, Any] = Field(alias="schema")


class SchemaInfo(BaseModel):
    """One entry of `GET /schemas`: a built-in or saved schema, as the webapp shows it."""

    id: int | None = None  # the number of a saved schema; null for a built-in one
    name: str
    description: str
    recommended_mode: Mode
    # `schema` is a reserved word in Pydantic, so we use `schema_` internally and serialize as `schema` 
    # (external reference is still `schema` based on the alias).
    schema_: dict[str, Any] = Field(alias="schema", serialization_alias="schema")
    has_extractor: bool = False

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
