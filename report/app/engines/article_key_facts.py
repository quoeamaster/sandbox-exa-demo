"""Engine for the `article_key_facts` shape: `{"articles": [{url, headline_fact, key_figures?}], "summary"?}`.

Reads `output.content`, never `extracted`: user-created schemas have no extractor.
"""

from typing import Any
from urllib.parse import urlparse

from app.models import (
    ExaRequest,
    ExaResponse,
    Figure,
    Finding,
    MissingOutputError,
    ReportContent,
    Source,
)

MAX_FINDINGS_WORDS = 500


def _is_type(node: Any, kind: str) -> bool:
    return isinstance(node, dict) and node.get("type") == kind


class ArticleKeyFactsEngine:
    name = "article_key_facts"

    def supports(self, schema: dict[str, Any]) -> bool:
        """An object schema with an `articles` array whose items have string `url` and `headline_fact`."""
        if not _is_type(schema, "object"):
            return False
        articles = (schema.get("properties") or {}).get("articles")
        if not _is_type(articles, "array") or not _is_type(articles.get("items"), "object"):
            return False
        item_props = articles["items"].get("properties") or {}
        return _is_type(item_props.get("url"), "string") and _is_type(
            item_props.get("headline_fact"), "string"
        )

    def transform(self, request: ExaRequest, response: ExaResponse) -> ReportContent:
        content = response.output.content if response.output else None
        if not isinstance(content, dict) or not isinstance(content.get("articles", []), list):
            raise MissingOutputError('response "output.content" is missing or has no "articles" list')

        titles = _title_lookup(response)
        sources: dict[str, Source] = {}
        facts: list[Finding] = []
        figures: list[Figure] = []

        for article in content.get("articles") or []:
            if not isinstance(article, dict):
                continue
            url, headline = _text(article.get("url")), _text(article.get("headline_fact"))
            if not url or not headline:
                continue
            if url not in sources:
                sources[url] = Source(
                    number=len(sources) + 1, title=titles.get(url) or _domain(url), url=url
                )
            number = sources[url].number
            facts.append(Finding(text=headline, source=number))
            for figure in article.get("key_figures") or []:
                if text := _text(figure):
                    figures.append(Figure(text=text, source=number))

        findings = _within_word_limit(facts)
        return ReportContent(
            summary=_text(content.get("summary")),
            findings=findings,
            omitted_findings=len(facts) - len(findings),
            figures=figures,
            sources=list(sources.values()),
        )


def _text(value: Any) -> str | None:
    """`value` stripped, or None if it is not a non-blank string."""
    return value.strip() or None if isinstance(value, str) else None


def _title_lookup(response: ExaResponse) -> dict[str, str]:
    """URL -> title, from `results` first, then from `output.grounding` citations."""
    titles: dict[str, str] = {}
    for result in response.results:
        if (title := _text(result.title)) and result.url not in titles:
            titles[result.url] = title
    for grounding in response.output.grounding if response.output else []:
        for citation in grounding.citations:
            if (title := _text(citation.title)) and citation.url not in titles:
                titles[citation.url] = title
    return titles


def _domain(url: str) -> str:
    host = urlparse(url).netloc or url
    return host.removeprefix("www.")


def _within_word_limit(facts: list[Finding]) -> list[Finding]:
    """Whole findings in order, stopping before the one that would pass the word limit."""
    kept, words = [], 0
    for fact in facts:
        words += len(fact.text.split())
        if words > MAX_FINDINGS_WORDS:
            break
        kept.append(fact)
    return kept
