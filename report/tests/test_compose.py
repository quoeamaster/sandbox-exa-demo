"""Report model -> HTML -> PDF (PRD 005c)."""

import io
import json
import logging
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path

import pytest
from pypdf import PdfReader

from app.compose import compose_html, compose_pdf, paragraphs
from app.models import ExaRequest, ExaResponse
from app.theme import FONTS
from app.transform import build_report

FIXTURES = Path(__file__).parent / "fixtures"
NOW = datetime(2026, 12, 28, 9, 30, tzinfo=UTC)
SCHEMA = json.loads((FIXTURES / "article_key_facts.schema.json").read_text())


def load(name: str) -> dict:
    return json.loads((FIXTURES / name).read_text())


def request(**overrides) -> ExaRequest:
    fields = {"query": "How is AI changing work?", "mode": "auto", "schema_name": "article_key_facts",
              "output_schema": SCHEMA} | overrides
    return ExaRequest(**fields)


def make_report(raw: dict, **overrides):
    return build_report(request(**overrides), ExaResponse.model_validate(raw), NOW)


def with_articles(articles: list, summary=None) -> dict:
    content = {"articles": articles}
    if summary is not None:
        content["summary"] = summary
    return {"request_id": "r", "mode": "auto", "results": [], "output": {"content": content}}


def embedded_fonts(pdf: PdfReader) -> set[str]:
    names = set()
    for page in pdf.pages:
        for font in page["/Resources"].get("/Font", {}).values():
            for descendant in font.get_object().get("/DescendantFonts", []):
                descriptor = descendant.get_object()["/FontDescriptor"].get_object()
                if {"/FontFile", "/FontFile2", "/FontFile3"} & descriptor.keys():
                    names.add(str(descriptor["/FontName"]).replace("-", " "))
    return names


@pytest.fixture(scope="module")
def auto_pdf() -> PdfReader:
    return PdfReader(io.BytesIO(compose_pdf(make_report(load("auto.json")))))


# ---- text helpers ----------------------------------------------------------------------------


def test_paragraphs_split_at_blank_lines():
    assert paragraphs("One.\n\n  \nTwo\nstill two.\n\n") == ["One.", "Two\nstill two."]
    assert paragraphs(None) == []
    assert paragraphs("   ") == []


# ---- summary and findings --------------------------------------------------------------------


def test_with_summary_shows_its_paragraphs_not_the_findings():
    html = compose_html(make_report(load("auto.json")))

    assert "<p>First paragraph of the summary.</p>" in html
    assert "<p>Second paragraph of the summary.</p>" in html
    assert '<ol class="findings">' not in html  # the findings text is still in the appendix JSON
    assert "<h2>Findings</h2>" not in html


def test_without_summary_shows_findings_with_source_marks_and_omitted_count():
    long = " ".join(["word"] * 200)
    raw = with_articles([
        {"url": "https://a.example", "headline_fact": "Short finding."},
        {"url": "https://b.example", "headline_fact": long},
        {"url": "https://c.example", "headline_fact": long},
        {"url": "https://d.example", "headline_fact": long},
    ])
    report = make_report(raw)
    assert report.content.omitted_findings == 2
    html = compose_html(report)

    assert "<h2>Summary</h2>" not in html
    assert "<h2>Findings</h2>" in html
    assert 'Short finding.&nbsp;<sup class="mark"><a href="#source-1">*1</a></sup>' in html
    assert "2 more findings are in the appendix." in html


def test_one_omitted_finding_is_singular():
    long = " ".join(["word"] * 200)
    raw = with_articles([{"url": f"https://{n}.example", "headline_fact": long} for n in range(2)])
    assert "1 more finding is in the appendix." in compose_html(make_report(raw))


# ---- figures and sources ---------------------------------------------------------------------


def test_figures_and_sources():
    html = compose_html(make_report(load("auto.json")))

    assert "<h2>Fact figures</h2>" in html
    assert '<td>30% fewer meetings</td><td class="number"><sup class="mark"><a href="#source-1">*1</a>' in html
    assert '<li id="source-1">' in html
    assert '<a class="source-url" href="https://alpha.example/study">https://alpha.example/study</a>' in html


def test_no_figures_and_no_sources_leaves_out_the_section():
    html = compose_html(make_report(with_articles([], summary="Only a summary.")))

    assert 'id="figures"' not in html
    assert "Fact figures" not in html


def test_zero_articles_and_no_summary_leaves_out_results_too():
    html = compose_html(make_report(with_articles([])))

    assert 'id="summary"' not in html
    assert 'id="request"' in html
    assert 'id="appendix"' in html


def test_non_web_url_is_not_a_link():
    html = compose_html(make_report(with_articles(
        [{"url": "javascript:alert(1)", "headline_fact": "Odd URL."}], summary="S.")))

    assert 'href="javascript:' not in html
    assert '<span class="source-url">javascript:alert(1)</span>' in html


# ---- request ---------------------------------------------------------------------------------


def test_request_fields_that_were_not_sent_are_left_out():
    html = compose_html(make_report(load("auto.json")))

    assert "<dt>Query</dt>" in html
    assert "<dt>Mode</dt>" in html
    for label in ("Objective", "Additional queries", "System prompt"):
        assert f"<dt>{label}</dt>" not in html


def test_request_fields_that_were_sent_are_shown():
    report = make_report(load("auto.json"), objective="Find trends.", system_prompt="Be brief.",
                         additional_queries=["remote work", "  "])
    html = compose_html(report)

    assert "<dt>Objective</dt>" in html and "Find trends." in html
    assert "<dt>System prompt</dt>" in html and "Be brief." in html
    assert '<span class="line">remote work</span>' in html
    assert '<span class="line">  </span>' not in html
    assert "<h3>outputSchema</h3>" in html
    assert "&#34;headline_fact&#34;" in html  # the schema as escaped JSON


def test_full_query_is_shown_although_the_title_is_cut():
    query = "word " * 40
    report = make_report(load("auto.json"), query=query)

    assert report.title.endswith("…")
    assert query.strip() in compose_html(report)


# ---- escaping --------------------------------------------------------------------------------


def test_text_from_exa_is_escaped():
    raw = with_articles(
        [{"url": "https://a.example", "headline_fact": "<script>alert(1)</script>",
          "key_figures": ["<b>9</b>"]}],
        summary="<img src=x onerror=alert(1)>",
    )
    html = compose_html(make_report(raw, query="<i>q</i>"))

    assert "<script>" not in html
    assert "<img src=x" not in html
    assert "<b>9</b>" not in html
    assert "<i>q</i>" not in html
    assert "&lt;img src=x onerror=alert(1)&gt;" in html


# ---- front pages -----------------------------------------------------------------------------


def test_front_page_shows_strip_brand_title_date_mode_and_sources():
    html = compose_html(make_report(load("auto.json")))

    assert '<section class="front">' in html
    assert '<div class="strip"></div>' in html
    assert "Findings report" in html
    assert "How is AI changing work?" in html
    assert "2026-12-28" in html
    assert "Exa auto search" in html
    assert "2026-12-28 · auto · 3 sources" in html
    assert 'src="data:image/svg+xml;base64,' in html


def test_standalone_html_embeds_the_stylesheet():
    html = compose_html(make_report(load("auto.json")), standalone=True)

    assert "<style>" in html
    assert "--color-plum" in html
    assert "<style>" not in compose_html(make_report(load("auto.json")))


# ---- PDF -------------------------------------------------------------------------------------


def test_pdf_embeds_all_fonts(auto_pdf):
    embedded = embedded_fonts(auto_pdf)
    for family in FONTS.values():
        assert any(family in name for name in embedded), (family, embedded)


def test_front_page_has_no_page_number_and_the_others_do(auto_pdf):
    count = len(auto_pdf.pages)
    assert count >= 4
    assert f"1 / {count}" not in auto_pdf.pages[0].extract_text()
    for number in range(2, count + 1):
        assert f"{number} / {count}" in auto_pdf.pages[number - 1].extract_text()


def test_each_section_starts_on_its_own_page(auto_pdf):
    texts = [page.extract_text() for page in auto_pdf.pages]

    assert "Findings report" in texts[0]
    assert "Summary" in texts[1]
    assert "Fact figures" in texts[2]
    assert "Search request" in texts[3]
    assert any("Raw response from Exa" in text for text in texts[4:])


def test_pdf_is_a4(auto_pdf):
    for page in auto_pdf.pages:
        assert (round(page.mediabox.width), round(page.mediabox.height)) == (595, 842)


def test_weasyprint_accepts_the_report_style(caplog):
    """WeasyPrint logs a warning for CSS it ignores and files it cannot load."""
    report = make_report(load("deep.json"))
    with caplog.at_level(logging.WARNING, logger="weasyprint"):
        logging.getLogger("weasyprint").propagate = True
        compose_pdf(report)

    assert [record.getMessage() for record in caplog.records] == []


# ---- sample command --------------------------------------------------------------------------


def test_sample_command_writes_pdf_and_html(tmp_path):
    request_file = tmp_path / "request.json"
    request_file.write_text(request().model_dump_json())
    subprocess.run(
        [sys.executable, "-m", "app.sample_report", str(request_file), str(FIXTURES / "auto.json"),
         str(tmp_path / "out"), "--name", "auto", "--no-summary"],
        check=True, capture_output=True,
    )

    assert (tmp_path / "out" / "auto.pdf").read_bytes().startswith(b"%PDF-")
    html = (tmp_path / "out" / "auto.html").read_text()
    assert "<style>" in html
    assert "<h2>Findings</h2>" in html  # --no-summary


def test_a_saved_schema_is_shown_with_its_number():
    raw = with_articles([{"url": "https://a.example", "headline_fact": "A"}])
    assert "my_schema (#12)" in compose_html(make_report(raw, schema_name="my_schema", schema_id=12))
    assert "(#" not in compose_html(make_report(raw))
