"""Helpers shared by the engines: reading text values, and numbering the sources."""

from typing import Any
from urllib.parse import urlparse

from app.models import ExaResponse, Source


def is_type(node: Any, kind: str) -> bool:
    """Whether the schema node `node` declares `"type": kind`."""
    return isinstance(node, dict) and node.get("type") == kind


def schema_properties(node: Any) -> dict[str, Any]:
    """The `properties` of a schema node; empty if there are none or they are malformed."""
    properties = node.get("properties") if isinstance(node, dict) else None
    return properties if isinstance(properties, dict) else {}


def clean_text(value: Any) -> str | None:
    """`value` stripped, or None if it is not a non-blank string."""
    return value.strip() or None if isinstance(value, str) else None


class SourceList:
    """The sources of one report, numbered from 1 in the order they are first used."""

    def __init__(self, response: ExaResponse) -> None:
        self._titles = _title_lookup(response)
        self._sources: dict[str, Source] = {}

    def number(self, url: str) -> int:
        """The source number of `url`: a new one the first time, the same one after that."""
        if url not in self._sources:
            self._sources[url] = Source(
                number=len(self._sources) + 1, title=self._titles.get(url) or _domain(url), url=url
            )
        return self._sources[url].number

    def all(self) -> list[Source]:
        return list(self._sources.values())


def _title_lookup(response: ExaResponse) -> dict[str, str]:
    """URL -> title, from `results` first, then from `output.grounding` citations."""
    titles: dict[str, str] = {}
    for result in response.results:
        if (title := clean_text(result.title)) and result.url not in titles:
            titles[result.url] = title
    for grounding in response.output.grounding if response.output else []:
        for citation in grounding.citations:
            if (title := clean_text(citation.title)) and citation.url not in titles:
                titles[citation.url] = title
    return titles


def _domain(url: str) -> str:
    try:
        host = urlparse(url).netloc or url
    except ValueError:  # e.g. "https://[broken"
        host = url
    return host.removeprefix("www.")
