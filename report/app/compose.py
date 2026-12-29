"""Report model (PRD 005b) -> template context -> HTML -> PDF (PRD 005c).

Knows nothing about schemas: it renders whatever an engine put in `report.content`.
"""

import base64
import json
import re
from functools import cache
from typing import Any

from markupsafe import Markup

from app.models import Report
from app.render import ASSETS_DIR, html_to_pdf, render_html
from app.theme import css_variables

TEMPLATE = "report.html"


@cache
def mark_data_uri() -> str:
    """The Exa mark as a data URI, so the HTML needs no file next to it."""
    svg = (ASSETS_DIR / "exa-mark.svg").read_bytes()
    return "data:image/svg+xml;base64," + base64.b64encode(svg).decode("ascii")


def paragraphs(text: str | None) -> list[str]:
    """Split text into paragraphs at blank lines; empty paragraphs are dropped."""
    if not text:
        return []
    return [part.strip() for part in re.split(r"\n\s*\n", text) if part.strip()]


def as_json(value: Any) -> str:
    """Indented JSON for the request's outputSchema and the appendix. Non-ASCII text is kept as is."""
    return json.dumps(value, indent=2, ensure_ascii=False)


def request_rows(report: Report) -> list[tuple[str, str | list[str]]]:
    """The search request as (label, value) rows; fields that were not sent are left out.

    The outputSchema is not a row: it is shown as JSON below the list.
    """
    request = report.request
    schema_name = request.schema_name or ""
    if request.schema_id is not None:  # names of saved schemas may repeat, the number does not
        schema_name = f"{schema_name} (#{request.schema_id})".strip()
    rows: list[tuple[str, str | list[str]]] = [
        ("Query", request.query),
        ("Mode", request.mode),
        ("Objective", request.objective or ""),
        ("Additional queries", [query for query in request.additional_queries or [] if query.strip()]),
        ("System prompt", request.system_prompt or ""),
        ("Schema name", schema_name),
    ]
    return [(label, value) for label, value in rows if value and (not isinstance(value, str) or value.strip())]


def report_context(report: Report) -> dict[str, Any]:
    """Everything the template needs, so it holds no logic beyond loops and `if`."""
    content = report.content
    return {
        "mark": mark_data_uri(),
        "inline_styles": None,
        "title": report.title,
        "date": report.generated_at.strftime("%Y-%m-%d"),
        "mode": report.request.mode,
        "summary": paragraphs(content.summary),
        "findings": content.findings,
        "omitted_findings": content.omitted_findings,
        "figures": content.figures,
        "sections": content.sections,
        "sources": content.sources,
        "request_rows": request_rows(report),
        "output_schema": as_json(report.request.output_schema) if report.request.output_schema else "",
        "raw_response": as_json(report.raw_response),
    }


def compose_html(report: Report, standalone: bool = False) -> str:
    """The report as HTML.

    :param standalone: embed the stylesheet, so the file can be opened in a browser for inspection.
        The bundled fonts are not embedded: a browser shows its own. The PDF is the reference.
    """
    context = report_context(report)
    if standalone:
        css = css_variables() + (ASSETS_DIR / "report.css").read_text()
        context["inline_styles"] = Markup(css.replace("</", "<\\/"))
    return render_html(TEMPLATE, **context)


def compose_pdf(report: Report) -> bytes:
    """The report as PDF bytes."""
    return html_to_pdf(compose_html(report))
