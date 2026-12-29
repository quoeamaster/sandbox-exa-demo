"""Output-schema repository: named Exa `outputSchema` definitions plus optional extractors.

A schema here can be referenced by name (`schema_name`) in a search request instead of sending
the JSON schema inline. An extractor turns Exa's synthesized `output.content` into simpler data.

Schemas register themselves at import time: each module-level `register(OutputSchemaDef(...))` call
(see the built-in schemas at the bottom) adds one entry to `_REGISTRY`. To add a schema, add another
`register(...)` call below; `names()`, `get()` and `GET /schemas` pick it up with no other change.

Schemas saved by users (PRD 011b) are not in `_REGISTRY`: they are stored by the `report` service.
`validate_for_saving()` checks them first.
"""

import json
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any, Literal

MAX_TOP_LEVEL_PROPERTIES = 10
MAX_NESTED_OBJECT_DEPTH = 1  # build-with-exa: "a handful of named fields, one nested object at most"

MAX_SAVED_SCHEMA_LENGTH = 20_000  # characters as JSON
FIELD_TYPES = ("string", "number", "integer", "boolean", "array", "object")

Extractor = Callable[[Any], dict[str, Any]]


def validate_output_schema(schema: dict[str, Any]) -> None:
    """Raise ValueError if `schema` is not an outputSchema `/search` handles well."""
    kind = schema.get("type")
    if kind == "text":
        description = schema.get("description")
        if not isinstance(description, str) or not description.strip():
            raise ValueError('a "text" output schema needs a non-empty "description"')
        return
    if kind != "object":
        raise ValueError('output schema "type" must be "object" or "text"')

    properties = schema.get("properties")
    if not isinstance(properties, dict) or not properties:
        raise ValueError('an "object" output schema needs non-empty "properties"')
    if len(properties) > MAX_TOP_LEVEL_PROPERTIES:
        raise ValueError(
            f"output schema has {len(properties)} top-level properties; the maximum is "
            f"{MAX_TOP_LEVEL_PROPERTIES}. Trim the schema: wide schemas fill poorly on /search"
        )
    for name, prop in properties.items():
        _check_node(prop, path=name, object_depth=0)


def _check_node(node: Any, path: str, object_depth: int) -> None:
    if not isinstance(node, dict):
        raise ValueError(f'output schema property "{path}" must be an object')
    kind = node.get("type")
    if kind == "array":
        items = node.get("items")
        if not isinstance(items, dict):
            raise ValueError(f'output schema array "{path}" must declare "items"')
        _check_node(items, path=f"{path}[]", object_depth=object_depth)
    elif kind == "object":
        depth = object_depth + 1
        if depth > MAX_NESTED_OBJECT_DEPTH:
            raise ValueError(
                f'output schema object "{path}" is nested too deep; '
                f"at most {MAX_NESTED_OBJECT_DEPTH} nested object level is allowed"
            )
        properties = node.get("properties", {})
        if not isinstance(properties, dict):
            raise ValueError(f'"properties" of output schema object "{path}" must be an object')
        for name, prop in properties.items():
            _check_node(prop, path=f"{path}.{name}", object_depth=depth)


def validate_for_saving(schema: dict[str, Any]) -> None:
    """Raise ValueError if `schema` may not be saved.

    Stricter than `validate_output_schema`: it also catches typing mistakes, before they cost an Exa search.
    """
    try:
        text = json.dumps(schema, ensure_ascii=False, allow_nan=False)
        text.encode()  # fails for half of a surrogate pair, which cannot be sent or stored
    except ValueError:
        raise ValueError("output schema has a value that is not valid JSON") from None
    if len(text) > MAX_SAVED_SCHEMA_LENGTH:
        raise ValueError(
            f"output schema has {len(text)} characters as JSON; the maximum is {MAX_SAVED_SCHEMA_LENGTH}"
        )
    validate_output_schema(schema)
    if schema["type"] == "object":
        _check_object(schema, path="")


def _check_object(node: dict[str, Any], path: str) -> None:
    where = f'object "{path}"' if path else "output schema"
    properties = node.get("properties")
    if not properties:
        raise ValueError(f'{where} needs non-empty "properties"')
    required = node.get("required", [])
    if not isinstance(required, list):
        raise ValueError(f'"required" of {where} must be a list of field names')
    for name in required:
        if not isinstance(name, str) or name not in properties:
            raise ValueError(f'"required" of {where} names {json.dumps(name)}, which is not in its "properties"')
    for name, prop in properties.items():
        _check_field(prop, path=f"{path}.{name}" if path else name)


def _check_field(node: dict[str, Any], path: str) -> None:
    kind = node.get("type")
    if kind not in FIELD_TYPES:
        raise ValueError(f'type of "{path}" is {json.dumps(kind)}; it must be one of {", ".join(FIELD_TYPES)}')
    if kind == "object":
        _check_object(node, path)
    elif kind == "array":
        if node["items"].get("type") == "array":
            raise ValueError(f'list "{path}" must not directly contain another list')
        _check_field(node["items"], path=f"{path}[]")


@dataclass(frozen=True)
class OutputSchemaDef:
    name: str
    description: str
    schema: dict[str, Any]
    recommended_mode: Literal["auto", "deep"] = "auto"
    extractor: Extractor | None = None


_REGISTRY: dict[str, OutputSchemaDef] = {}


def register(definition: OutputSchemaDef) -> OutputSchemaDef:
    if definition.name in _REGISTRY:
        raise ValueError(f'output schema "{definition.name}" is already registered')
    validate_output_schema(definition.schema)
    _REGISTRY[definition.name] = definition
    return definition


def get(name: str) -> OutputSchemaDef:
    try:
        return _REGISTRY[name]
    except KeyError:
        raise KeyError(f'unknown schema_name "{name}"; known: {", ".join(names()) or "none"}') from None


def names() -> list[str]:
    return sorted(_REGISTRY)


# ---- built-in schemas -------------------------------------------------------------------------


def _extract_article_rows(content: Any) -> dict[str, Any]:
    """Flatten `{"articles": [...]}` into one row per article."""
    articles = content.get("articles", []) if isinstance(content, dict) else []
    rows = [
        {
            "url": a.get("url"),
            "headline_fact": a.get("headline_fact"),
            "key_figures": list(a.get("key_figures") or []),
        }
        for a in articles
        if isinstance(a, dict) and a.get("url")
    ]
    return {"rows": rows}


ARTICLE_KEY_FACTS = register(
    OutputSchemaDef(
        name="article_key_facts",
        description="Per article: its URL, main fact and key figures; plus a summary of all findings.",
        schema={
            "type": "object",
            "properties": {
                "articles": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "url": {"type": "string"},
                            "headline_fact": {"type": "string"},
                            "key_figures": {"type": "array", "items": {"type": "string"}},
                        },
                        "required": ["url", "headline_fact"],
                    },
                },
                # The instruction is here, not in the system prompt, so every search gets a summary.
                "summary": {
                    "type": "string",
                    "description": "Summary of the findings across all articles, in plain prose, "
                    "at most 500 words.",
                },
            },
            "required": ["articles", "summary"],
        },
        extractor=_extract_article_rows,
    )
)

# Selected by default in the webapp (`DEFAULT_SCHEMA_NAME` in webapp/src/types/search.ts): keep the name in sync.
TEXT_BRIEFING = register(
    OutputSchemaDef(
        name="text_briefing",
        description="A written briefing on the query, as plain text.",
        schema={
            "type": "text",
            "description": "A research briefing in plain prose without markdown, at most 500 words, in short "
            "paragraphs. Start with a two-sentence conclusion, then describe the main developments in order of "
            "importance with dates and figures, and end with the open questions.",
        },
    )
)
