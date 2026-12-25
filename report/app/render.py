"""Template + stylesheet -> PDF."""

from pathlib import Path
from typing import Any

from jinja2 import Environment, FileSystemLoader, StrictUndefined
from weasyprint import CSS, HTML
from weasyprint.text.fonts import FontConfiguration

from app.theme import css_variables

ASSETS_DIR = Path(__file__).parent / "assets"

_templates = Environment(
    loader=FileSystemLoader(ASSETS_DIR), autoescape=True, undefined=StrictUndefined
)


def render_pdf(template: str, **context: Any) -> bytes:
    """Render a template from the assets folder in the report style.

    :param template: file name in the assets folder, e.g. `sample.html`.
    :param context: values for the template. Text is escaped; charts are passed as `Markup`.
    :return: the PDF file's content, with the fonts embedded.
    """
    html = _templates.get_template(template).render(**context)
    fonts = FontConfiguration()
    stylesheets = [
        CSS(string=css_variables(), font_config=fonts),
        CSS(filename=ASSETS_DIR / "report.css", font_config=fonts),
    ]
    document = HTML(string=html, base_url=str(ASSETS_DIR))
    return document.write_pdf(stylesheets=stylesheets, font_config=fonts)
