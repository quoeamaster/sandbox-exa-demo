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

# JSON keys of the `article_key_facts` shape, in the schema and in `output.content`.
KEY_ARTICLES = "articles"
KEY_URL = "url"
KEY_HEADLINE_FACT = "headline_fact"
KEY_KEY_FIGURES = "key_figures"
KEY_SUMMARY = "summary"

# Word budget for the findings section of the PDF only (see `_within_word_limit_for_reporting`).
# Not a limit on the data: Exa's `summary` is capped at 500 words by the schema itself, and the
# full, uncut response is kept in `Report.raw_response` and stored in the database (005d).
MAX_REPORTED_FINDINGS_WORDS = 300


def _is_type(node: Any, kind: str) -> bool:
    return isinstance(node, dict) and node.get("type") == kind


class ArticleKeyFactsEngine:
    name = "article_key_facts"

    def supports(self, schema: dict[str, Any]) -> bool:
        """An object schema with an `articles` array whose items have string `url` and `headline_fact`.
        Key figures are optional. The schema may have other properties, including a `summary` string.
        """
        if not _is_type(schema, "object"):
            return False
        articles = (schema.get("properties") or {}).get(KEY_ARTICLES)
        if not _is_type(articles, "array") or not _is_type(articles.get("items"), "object"):
            return False
        item_props = articles["items"].get("properties") or {}
        return _is_type(item_props.get(KEY_URL), "string") and _is_type(
            item_props.get(KEY_HEADLINE_FACT), "string"
        )

    def transform(self, request: ExaRequest, response: ExaResponse) -> ReportContent:
        content = response.output.content if response.output else None
        if not isinstance(content, dict) or not isinstance(content.get(KEY_ARTICLES, []), list):
            raise MissingOutputError(f'response "output.content" is missing or has no "{KEY_ARTICLES}" list')

        titles = _title_lookup(response)
        sources: dict[str, Source] = {}
        facts: list[Finding] = []
        figures: list[Figure] = []

        for article in content.get(KEY_ARTICLES) or []:
            if not isinstance(article, dict):
                continue
            url, headline = _text(article.get(KEY_URL)), _text(article.get(KEY_HEADLINE_FACT))
            if not url or not headline:
                continue
            if url not in sources:
                sources[url] = Source(
                    number=len(sources) + 1, title=titles.get(url) or _domain(url), url=url
                )
            number = sources[url].number
            facts.append(Finding(text=headline, source=number))
            for figure in article.get(KEY_KEY_FIGURES) or []:
                if text := _text(figure):
                    figures.append(Figure(text=text, source=number))

        findings = _within_word_limit_for_reporting(facts)
        return ReportContent(
            summary=_text(content.get(KEY_SUMMARY)),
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


def _within_word_limit_for_reporting(facts: list[Finding]) -> list[Finding]:
    """The findings to print in the PDF: whole findings in Exa's order, stopping before the one that
    would pass `MAX_REPORTED_FINDINGS_WORDS`.

    Why: the findings section stands in for the summary when Exa sent none, so it gets a short
    reading budget (less than a page). Without it a deep search fills pages with headlines
    (e.g. 660 words for 18 articles) and the report is hard to read.

    This trims the report view only, never the data: the caller counts the rest in
    `omitted_findings` (the PDF says "N more findings are in the appendix"), every headline stays in
    `Report.raw_response` (the appendix), and the database stores the full response (005d).
    """
    kept, words = [], 0
    for fact in facts:
        words += len(fact.text.split())
        if words > MAX_REPORTED_FINDINGS_WORDS:
            break
        kept.append(fact)
    return kept
