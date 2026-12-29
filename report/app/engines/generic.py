"""Generic engine: lays out the output of any schema by fixed rules (PRD 011a).

Used when no specific engine matches. The schema gives the fields and their order; how a field is shown
depends on its value, so a value that does not fit its schema is still shown and never fails the report:

    top-level `summary` text      -> the summary
    other single values           -> rows of the "Overview" section
    object                        -> section with label and value
    list of single values         -> section with bullets
    list of objects               -> section with a table, or one block per item if it has many columns

Every value that is a URL becomes a source mark. Fields the schema does not name are only in the appendix.
"""

import json
import re
from typing import Any

from app.engines.common import SourceList, clean_text, is_type, schema_properties
from app.models import (
    BlocksSection,
    Entry,
    ExaRequest,
    ExaResponse,
    FieldsSection,
    LabelledValue,
    ListSection,
    MissingOutputError,
    ReportContent,
    Section,
    TableSection,
    Value,
)

KEY_SUMMARY = "summary"
OVERVIEW_TITLE = "Overview"

# More columns than this do not fit an A4 page. Columns with only source marks are narrow: not counted.
MAX_TABLE_COLUMNS = 4

_URL = re.compile(r"https?://[^\s/]\S*", re.IGNORECASE)


class GenericEngine:
    name = "generic"

    def supports(self, schema: dict[str, Any]) -> bool:
        """A text schema, or an object schema with at least one property."""
        return is_type(schema, "text") or (is_type(schema, "object") and bool(schema_properties(schema)))

    def transform(self, request: ExaRequest, response: ExaResponse) -> ReportContent:
        schema = request.output_schema or {}
        content = response.output.content if response.output else None
        sources = SourceList(response)

        summary: str | None = None
        sections: list[Section] = []
        if is_type(schema, "text"):
            if not isinstance(content, str):
                raise MissingOutputError('response "output.content" is missing or is not a text')
            summary = clean_text(content)
        else:
            if not isinstance(content, dict):
                raise MissingOutputError('response "output.content" is missing or is not an object')
            properties = schema_properties(schema)
            if isinstance(content.get(KEY_SUMMARY), str) and KEY_SUMMARY in properties:
                summary = clean_text(content[KEY_SUMMARY])
                properties = {name: node for name, node in properties.items() if name != KEY_SUMMARY}
            sections = _sections(properties, content, sources)

        # Pages Exa cites as evidence but that are not in the content itself: listed after the others.
        for grounding in response.output.grounding if response.output else []:
            for citation in grounding.citations:
                if url := clean_text(citation.url):
                    sources.number(url)
        return ReportContent(summary=summary, sections=sections, sources=sources.all())


def make_label(name: str) -> str:
    """A field name as a label: `headline_fact` and `headlineFact` become `Headline fact`."""
    words = re.sub(r"(?<=[a-z0-9])(?=[A-Z])", " ", name)
    words = re.sub(r"[_\-\s]+", " ", words).strip()
    text = " ".join(word if word.isupper() else word.lower() for word in words.split(" "))
    return text[:1].upper() + text[1:] or name


def _sections(properties: dict[str, Any], content: dict[str, Any], sources: SourceList) -> list[Section]:
    """One section per list or object, in schema order, after the overview of the single values."""
    overview: list[LabelledValue] = []
    sections: list[Section] = []
    for name, node in properties.items():
        value, label = content.get(name), make_label(name)
        if isinstance(value, list):
            items = node.get("items") if isinstance(node, dict) else None
            section = _list_section(label, value, schema_properties(items), sources)
        elif isinstance(value, dict) and (fields := schema_properties(node)):
            rows = _labelled_values(fields, value, sources)
            section = FieldsSection(title=label, rows=rows) if rows else None
        else:
            section = None
            if shown := _value(value, sources):
                overview.append(LabelledValue(label=label, value=shown))
        if section:
            sections.append(section)
    if overview:
        sections.insert(0, FieldsSection(title=OVERVIEW_TITLE, rows=overview))
    return sections


def _list_section(
    title: str, items: list[Any], fields: dict[str, Any], sources: SourceList
) -> Section | None:
    items = [item for item in items if not _is_blank(item)]
    if not fields or not all(isinstance(item, dict) for item in items):
        entries = [_entry(item, sources) for item in items]
        return ListSection(title=title, entries=entries) if entries else None

    rows = [row for item in items if any(row := [_value(item.get(name), sources) for name in fields])]
    if not rows:
        return None
    labels = [make_label(name) for name in fields]
    text_columns = [column for column in zip(*rows, strict=True) if not _only_sources(column)]
    if len(text_columns) <= MAX_TABLE_COLUMNS:
        return TableSection(title=title, columns=labels, rows=rows)
    return BlocksSection(title=title, blocks=[
        [LabelledValue(label=label, value=value) for label, value in zip(labels, row, strict=True) if value]
        for row in rows
    ])


def _labelled_values(
    fields: dict[str, Any], values: dict[str, Any], sources: SourceList
) -> list[LabelledValue]:
    """The fields that have a value, in schema order."""
    return [
        LabelledValue(label=make_label(name), value=value)
        for name in fields
        if (value := _value(values.get(name), sources))
    ]


def _only_sources(column: tuple[Value, ...]) -> bool:
    entries = [entry for value in column for entry in value]
    return bool(entries) and all(entry.source is not None for entry in entries)


def _is_blank(value: Any) -> bool:
    """Null, blank text, and lists or objects that hold nothing else. `0` and `false` are values."""
    if isinstance(value, dict):
        return all(_is_blank(item) for item in value.values())
    if isinstance(value, list):
        return all(_is_blank(item) for item in value)
    return value is None or (isinstance(value, str) and not value.strip())


def _value(value: Any, sources: SourceList) -> Value:
    """A value as entries: one per item for a list, none if it is missing or blank."""
    items = value if isinstance(value, list) else [value]
    return [_entry(item, sources) for item in items if not _is_blank(item)]


def _entry(value: Any, sources: SourceList) -> Entry:
    """One non-blank value: a URL as its source number, anything else as text."""
    if isinstance(value, str):
        text = value.strip()
        return Entry(source=sources.number(text)) if _URL.fullmatch(text) else Entry(text=text)
    if isinstance(value, bool):
        return Entry(text="Yes" if value else "No")
    if isinstance(value, (int, float)):
        return Entry(text=str(value))
    return Entry(text=json.dumps(value, ensure_ascii=False))
