"""Engine for the `article_key_facts` shape: `{"articles": [{url, headline_fact, key_figures?}], "summary"?}`.

Reads `output.content`, never `extracted`: user-created schemas have no extractor.
"""

from typing import Any

from app.engines.common import SourceList, clean_text, is_type, schema_properties
from app.models import (
    ExaRequest,
    ExaResponse,
    Figure,
    Finding,
    MissingOutputError,
    ReportContent,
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


class ArticleKeyFactsEngine:
    name = "article_key_facts"

    def supports(self, schema: dict[str, Any]) -> bool:
        """Exactly this shape: `summary` and `key_figures` may be missing, but any other field, or a field of
        another type, is not supported. This engine would leave it out of the report without a word, e.g. in
        an edited copy of the built-in schema; the generic engine shows it.
        """
        if not is_type(schema, "object"):
            return False
        properties = schema_properties(schema)
        articles = properties.get(KEY_ARTICLES)
        if not is_type(articles, "array") or not is_type(articles.get("items"), "object"):
            return False
        fields = schema_properties(articles["items"])
        figures = fields.get(KEY_KEY_FIGURES)
        return (
            properties.keys() <= {KEY_ARTICLES, KEY_SUMMARY}
            and fields.keys() <= {KEY_URL, KEY_HEADLINE_FACT, KEY_KEY_FIGURES}
            and is_type(fields.get(KEY_URL), "string")
            and is_type(fields.get(KEY_HEADLINE_FACT), "string")
            and (KEY_SUMMARY not in properties or is_type(properties[KEY_SUMMARY], "string"))
            and (
                KEY_KEY_FIGURES not in fields
                or (is_type(figures, "array") and is_type(figures.get("items"), "string"))
            )
        )

    def transform(self, request: ExaRequest, response: ExaResponse) -> ReportContent:
        content = response.output.content if response.output else None
        if not isinstance(content, dict) or not isinstance(content.get(KEY_ARTICLES, []), list):
            raise MissingOutputError(f'response "output.content" is missing or has no "{KEY_ARTICLES}" list')

        sources = SourceList(response)
        facts: list[Finding] = []
        figures: list[Figure] = []

        for article in content.get(KEY_ARTICLES) or []:
            if not isinstance(article, dict):
                continue
            url, headline = clean_text(article.get(KEY_URL)), clean_text(article.get(KEY_HEADLINE_FACT))
            if not url or not headline:
                continue
            number = sources.number(url)
            facts.append(Finding(text=headline, source=number))
            for figure in article.get(KEY_KEY_FIGURES) or []:
                if text := clean_text(figure):
                    figures.append(Figure(text=text, source=number))

        findings = _within_word_limit_for_reporting(facts)
        return ReportContent(
            summary=clean_text(content.get(KEY_SUMMARY)),
            findings=findings,
            omitted_findings=len(facts) - len(findings),
            figures=figures,
            sources=sources.all(),
        )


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
