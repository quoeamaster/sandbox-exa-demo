"""Exa request + response -> Report, through the `article_key_facts` engine (PRD 005b)."""

import copy
import json
from datetime import UTC, datetime
from pathlib import Path

import pytest

from app.engines.article_key_facts import MAX_REPORTED_FINDINGS_WORDS as LIMIT
from app.models import ExaRequest, ExaResponse
from app.transform import MissingOutputError, UnsupportedSchemaError, build_report, make_title

FIXTURES = Path(__file__).parent / "fixtures"
NOW = datetime(2026, 12, 28, 9, 30, tzinfo=UTC)


def load(name: str) -> dict:
    return json.loads((FIXTURES / name).read_text())


SCHEMA = load("article_key_facts.schema.json")


def request(**overrides) -> ExaRequest:
    fields = {"query": "How is AI changing work?", "mode": "auto", "schema_name": "article_key_facts",
              "output_schema": SCHEMA} | overrides
    return ExaRequest(**fields)


def report_for(raw: dict, **overrides):
    return build_report(request(**overrides), ExaResponse.model_validate(raw), NOW)


def with_articles(articles: list, summary=None) -> dict:
    content = {"articles": articles}
    if summary is not None:
        content["summary"] = summary
    return {"request_id": "r", "mode": "auto", "results": [], "output": {"content": content}}


# ---- fixtures end to end -----------------------------------------------------------------------


def test_auto_fixture():
    report = report_for(load("auto.json"))
    content = report.content

    assert report.title == "How is AI changing work?"
    assert report.generated_at == NOW
    assert report.request.schema_name == "article_key_facts"
    assert content.summary == "First paragraph of the summary.\n\nSecond paragraph of the summary."
    assert [(f.text, f.source) for f in content.findings] == [
        ("Alpha finds teams meet less often.", 1),
        ("Beta reports managers spend more time on reviews.", 2),
        ("Alpha also finds shorter meetings.", 1),  # repeated URL keeps its number
        ("Gamma sees slower hiring.", 3),
    ]
    assert content.omitted_findings == 0
    assert [(f.text, f.source) for f in content.figures] == [
        ("30% fewer meetings", 1), ("120 teams studied", 1), ("hiring down 12%", 3),
    ]
    assert [(s.number, s.title, s.url) for s in content.sources] == [
        (1, "Alpha study on remote teams", "https://alpha.example/study"),
        (2, "Beta survey of managers", "https://www.beta.example/survey"),
        (3, "Gamma field report", "https://gamma.example/report"),
    ]


def test_deep_fixture_titles_from_grounding_and_domain():
    report = report_for(load("deep.json"), mode="deep")
    content = report.content

    assert content.summary is None
    assert len(content.findings) == 3  # the article without a URL and the blank headline are skipped
    assert [(s.number, s.title) for s in content.sources] == [
        (1, "Delta labour statistics"),  # from results
        (2, "Epsilon business news"),    # only in grounding
        (3, "zeta.example"),             # no title anywhere: the domain
    ]
    assert len(content.figures) == 4


def test_raw_response_leaves_out_extracted_and_keeps_the_rest():
    raw = load("auto.json")
    report = report_for(raw)
    assert "extracted" not in report.raw_response
    assert report.raw_response["request_id"] == raw["request_id"]
    assert report.raw_response["results"][0]["highlights"] == ["Alpha highlight."]  # extra field kept


# ---- summary -----------------------------------------------------------------------------------


@pytest.mark.parametrize("summary, expected", [
    ("Exa wrote this.", "Exa wrote this."),
    ("   \n ", None),
    (None, None),
])
def test_summary(summary, expected):
    raw = with_articles([{"url": "https://a.example", "headline_fact": "A fact."}], summary=summary)
    assert report_for(raw).content.summary == expected


def test_long_summary_is_never_cut():
    long = " ".join(["word"] * 700)
    raw = with_articles([{"url": "https://a.example", "headline_fact": "A fact."}], summary=long)
    assert report_for(raw).content.summary == long


# ---- findings word limit -----------------------------------------------------------------------


def test_findings_stop_at_the_word_budget_and_count_the_rest():
    # one-word findings: exactly LIMIT of them fit, whatever the budget is set to
    articles = [{"url": f"https://s{i}.example", "headline_fact": "fact", "key_figures": [f"fig {i}"]}
                for i in range(LIMIT + 2)]
    content = report_for(with_articles(articles)).content

    assert len(content.findings) == LIMIT
    assert content.omitted_findings == 2
    assert len(content.figures) == LIMIT + 2  # figures of omitted findings are kept
    assert len(content.sources) == LIMIT + 2


def test_a_finding_that_would_pass_the_budget_ends_the_list():
    articles = [
        {"url": "https://a.example", "headline_fact": " ".join(["w"] * (LIMIT - 50))},
        {"url": "https://b.example", "headline_fact": " ".join(["w"] * 60)},
        {"url": "https://c.example", "headline_fact": "short"},  # would fit, but the list has ended
    ]
    content = report_for(with_articles(articles)).content
    assert len(content.findings) == 1
    assert content.omitted_findings == 2


# ---- edge cases --------------------------------------------------------------------------------


def test_no_key_figures():
    raw = with_articles([{"url": "https://a.example", "headline_fact": "A.", "key_figures": None},
                         {"url": "https://b.example", "headline_fact": "B."}])
    assert report_for(raw).content.figures == []


def test_zero_articles_gives_empty_lists():
    content = report_for(with_articles([])).content
    assert (content.findings, content.figures, content.sources, content.omitted_findings) == ([], [], [], 0)


def test_long_query_title():
    query = "  What   are the\nmeasurable effects of generative AI adoption on hiring, wages and job "\
            "satisfaction across professional services firms in 2026?  "
    title = make_title(query)
    assert len(title) <= 80
    assert title.endswith("…")
    assert "  " not in title and "\n" not in title
    assert query.split()[0] == title.split()[0]
    assert title[:-1] == title[:-1].rstrip()  # cut at a word, not mid-word followed by a space
    assert " ".join(query.split()).startswith(title[:-1])


def test_short_query_title_is_kept():
    assert make_title("AI\tand  work") == "AI and work"


def test_single_long_word_title_is_hard_cut():
    title = make_title("x" * 120)
    assert title == "x" * 79 + "…"


# ---- errors ------------------------------------------------------------------------------------


def test_no_schema_is_unsupported():
    with pytest.raises(UnsupportedSchemaError):
        report_for(load("auto.json"), output_schema=None, schema_name=None)


def test_unknown_shape_is_unsupported():
    schema = {"type": "object", "properties": {"companies": {"type": "array", "items": {"type": "string"}}}}
    with pytest.raises(UnsupportedSchemaError):
        report_for(load("auto.json"), output_schema=schema)


@pytest.mark.parametrize("output", [
    None,
    {"content": "plain text, not an object"},
    {"content": {"articles": "not a list"}},
])
def test_missing_output(output):
    raw = load("auto.json") | {"output": output}
    with pytest.raises(MissingOutputError):
        report_for(raw)


def test_same_shape_with_other_name_and_extra_properties_works():
    schema = copy.deepcopy(SCHEMA)
    schema["properties"]["articles"]["items"]["properties"]["author"] = {"type": "string"}
    schema["properties"]["region"] = {"type": "string"}
    report = report_for(load("auto.json"), schema_name="my_custom_schema", output_schema=schema)
    assert len(report.content.findings) == 4
