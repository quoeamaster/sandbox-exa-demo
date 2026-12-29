"""Generic engine: any schema -> sections -> HTML (PRD 011a)."""

import copy
import json
from datetime import UTC, datetime
from pathlib import Path

import pytest

from app.compose import compose_html, compose_pdf
from app.engines.generic import make_label
from app.models import ExaRequest, ExaResponse
from app.transform import MissingOutputError, build_report

FIXTURES = Path(__file__).parent / "fixtures"
COMPANIES = json.loads((FIXTURES / "companies.json").read_text())
ARTICLE_SCHEMA = json.loads((FIXTURES / "article_key_facts.schema.json").read_text())
NOW = datetime(2026, 12, 29, tzinfo=UTC)
TEXT, NUMBER = {"type": "string"}, {"type": "number"}


def report_for(schema: dict, content, **response):
    raw = {"request_id": "r", "results": [], "output": {"content": content}} | response
    return build_report(ExaRequest(query="q", output_schema=schema), ExaResponse.model_validate(raw), NOW)


def content_for(properties: dict, content: dict, **response):
    return report_for({"type": "object", "properties": properties}, content, **response).content


def list_of(**fields) -> dict:
    return {"type": "array", "items": {"type": "object", "properties": fields}}


def plain(value) -> list:
    """A value as texts and source numbers."""
    return [entry.text if entry.source is None else entry.source for entry in value]


def plain_rows(section) -> list:
    return [(row.label, plain(row.value)) for row in section.rows]


@pytest.fixture(scope="module")
def companies():
    return build_report(
        ExaRequest(**COMPANIES["request"]), ExaResponse.model_validate(COMPANIES["response"]), NOW
    )


# ---- from field to section -------------------------------------------------------------------


def test_fixture_gives_overview_then_sections_in_schema_order(companies):
    content = companies.content
    assert content.summary.startswith("Investors favour")
    assert [(s.kind, s.title) for s in content.sections] == [
        ("fields", "Overview"), ("table", "Companies"), ("fields", "Outlook"), ("list", "Open questions"),
    ]
    overview, table, outlook, questions = content.sections
    assert plain_rows(overview) == [
        ("Verdict", ["The market is consolidating."]), ("Deal count", ["3"]), ("Is growing", ["No"]),
    ]
    assert table.columns == ["Name", "Url", "Funding", "Founders"]
    assert [[plain(value) for value in row] for row in table.rows] == [
        [["Acme"], [1], ["$12M"], ["A. Doe", "B. Roe"]],
        [["Globex"], [2], [], ["C. Poe"]],
        [["Acme Labs"], [1], ["$3M"], []],
    ]
    assert plain_rows(outlook) == [("Next year", ["Fewer but larger rounds."])]  # the blank risk is left out
    assert plain(questions.entries) == ["Who buys first?", "Will prices fall?"]


def test_fixture_sources_are_numbered_once_and_cited_pages_follow(companies):
    assert [(s.number, s.title, s.url) for s in companies.content.sources] == [
        (1, "Acme raises $12M", "https://acme.example/news"),  # title from results
        (2, "Globex home", "https://www.globex.example/"),  # title from grounding
        (3, "Robotics in Q4", "https://market.example/q4"),  # only cited, not in the content
    ]


@pytest.mark.parametrize(("columns", "kind"), [(4, "table"), (5, "blocks")])
def test_table_up_to_four_columns_then_blocks(columns, kind):
    names = [f"field_{i}" for i in range(columns)]
    item = dict.fromkeys(names, "x") | {"url": "https://a.example/1"}  # the URL column does not count
    [section] = content_for({"rows": list_of(url=TEXT, **dict.fromkeys(names, TEXT))}, {"rows": [item]}).sections
    assert section.kind == kind


def test_blocks_leave_out_missing_values():
    fields = dict.fromkeys("abcde", TEXT)
    items = [dict.fromkeys("abcde", "x"), {"a": "only a", "b": None}]
    [section] = content_for({"rows": list_of(**fields)}, {"rows": items}).sections
    assert [[row.label for row in block] for block in section.blocks] == [["A", "B", "C", "D", "E"], ["A"]]


def test_text_schema_becomes_the_summary():
    content = report_for({"type": "text", "description": "A paragraph"}, "One.\n\nTwo.").content
    assert (content.summary, content.sections) == ("One.\n\nTwo.", [])


@pytest.mark.parametrize(("name", "label"), [
    ("headline_fact", "Headline fact"), ("headlineFact", "Headline fact"), ("url", "Url"),
    ("GDP_growth", "GDP growth"), ("Market-Size", "Market size"), ("_", "_"),
])
def test_labels(name, label):
    assert make_label(name) == label


# ---- values ----------------------------------------------------------------------------------


def test_zero_and_false_are_values_blank_ones_are_not():
    properties = {"zero": NUMBER, "no": {"type": "boolean"}, "blank": TEXT, "null": TEXT, "absent": TEXT}
    [overview] = content_for(properties, {"zero": 0, "no": False, "blank": "  ", "null": None}).sections
    assert plain_rows(overview) == [("Zero", ["0"]), ("No", ["No"])]


def test_sections_without_a_value_are_left_out():
    properties = {
        "names": {"type": "array", "items": TEXT}, "rows": list_of(a=TEXT), "facts": {"type": "object", "properties": {"a": TEXT}},
    }
    content = content_for(properties, {"names": ["", None], "rows": [{"a": " "}, {}], "facts": {"a": None}})
    assert content.sections == []


def test_values_that_do_not_fit_the_schema_are_still_shown():
    properties = {"names": {"type": "array", "items": TEXT}, "rows": list_of(a=TEXT), "note": TEXT,
                  "facts": {"type": "object", "properties": {"a": TEXT}}, "odd": "not a schema node"}
    content = content_for(properties, {
        "names": [{"x": "é"}, "plain"], "rows": ["text instead of an object"], "note": {"x": 1},
        "facts": "text", "odd": [1],
    })
    assert [(s.kind, s.title) for s in content.sections] == [
        ("fields", "Overview"), ("list", "Names"), ("list", "Rows"), ("list", "Odd"),
    ]
    assert plain_rows(content.sections[0]) == [("Note", ['{"x": 1}']), ("Facts", ["text"])]
    assert plain(content.sections[1].entries) == ['{"x": "é"}', "plain"]


def test_only_a_value_that_is_a_whole_url_becomes_a_source():
    properties = {"link": TEXT, "text": TEXT, "broken": TEXT}
    content = content_for(properties, {
        "link": " https://www.a.example/x ", "text": "see https://b.example/", "broken": "https://[broken",
    })
    assert plain_rows(content.sections[0]) == [
        ("Link", [1]), ("Text", ["see https://b.example/"]), ("Broken", [2]),
    ]
    assert [s.title for s in content.sources] == ["a.example", "https://[broken"]


# ---- errors ----------------------------------------------------------------------------------


@pytest.mark.parametrize(("schema", "output"), [
    ({"type": "object", "properties": {"a": TEXT}}, None),
    ({"type": "object", "properties": {"a": TEXT}}, {"content": "a text"}),
    ({"type": "text", "description": "d"}, None),
    ({"type": "text", "description": "d"}, {"content": {"a": "an object"}}),
])
def test_missing_output(schema, output):
    with pytest.raises(MissingOutputError):
        report_for(schema, None, output=output)


# ---- HTML and PDF ----------------------------------------------------------------------------


def test_html_shows_every_kind_of_section(companies):
    html = compose_html(companies)
    before_appendix = html.split('id="request"')[0]
    assert "<h2>Findings</h2>" not in html
    assert "<h2>Companies</h2>" in html
    assert "<th>Founders</th>" in html
    assert '<td><span class="line">A. Doe</span><span class="line">B. Roe</span></td>' in html
    assert "<td>–</td>" in html
    assert '<a href="#source-1">*1</a>' in html
    assert "<dt>Verdict</dt>" in html
    assert "<li>Who buys first?</li>" in html
    assert "<h2>Sources</h2>" in html and "Fact figures" not in html
    assert "only in the appendix" in html and "only in the appendix" not in before_appendix


def test_blocks_are_rendered():
    schema = {"type": "object", "properties": {"rows": list_of(**dict.fromkeys("abcde", TEXT))}}
    html = compose_html(report_for(schema, {"rows": [dict.fromkeys("abcde", "x")] * 2}))
    assert html.count('<div class="block">') == 2


def test_empty_output_gives_a_report_without_results():
    report = report_for({"type": "object", "properties": {"a": TEXT}}, {})
    html = compose_html(report)
    assert 'id="summary"' not in html and 'id="figures"' not in html
    assert compose_pdf(report).startswith(b"%PDF-")


def test_values_are_escaped():
    schema = {"type": "object", "properties": {"note": TEXT, "names": {"type": "array", "items": TEXT}, "rows": list_of(a=TEXT)}}
    evil = "<script>alert(1)</script>"
    html = compose_html(report_for(schema, {"note": evil, "names": [evil], "rows": [{"a": evil}]}))
    assert "<script" not in html


def test_edited_copy_of_the_builtin_schema_shows_the_new_fields():
    schema = copy.deepcopy(ARTICLE_SCHEMA)
    schema["properties"]["articles"]["items"]["properties"]["sentiment"] = TEXT
    schema["properties"]["region"] = TEXT
    article = {"url": "https://a.example/", "headline_fact": "A fact.", "key_figures": ["3%"], "sentiment": "hopeful"}
    html = compose_html(report_for(schema, {"summary": "S.", "articles": [article], "region": "Europe"}))
    results = html.split('id="request"')[0]
    assert "<th>Sentiment</th>" in results and "<td>hopeful</td>" in results
    assert "Europe" in results
