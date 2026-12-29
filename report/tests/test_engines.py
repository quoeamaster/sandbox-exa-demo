"""Engine registry: lookup by schema shape, duplicates, and adding an engine without other changes."""

import copy
from datetime import datetime
import json
from pathlib import Path

import pytest

from app import engines
from app.engines.article_key_facts import ArticleKeyFactsEngine
from app.models import ExaRequest, ExaResponse, Finding, ReportContent
from app.transform import build_report

SCHEMA = json.loads((Path(__file__).parent / "fixtures" / "article_key_facts.schema.json").read_text())


@pytest.fixture
def registry(monkeypatch):
    """A copy of the registry without the generic engine, which would take every schema before a new engine."""
    specific = [engine for engine in engines._REGISTRY if engine.name != "generic"]
    monkeypatch.setattr(engines, "_REGISTRY", specific)
    return engines


def test_article_key_facts_is_registered():
    assert "article_key_facts" in engines.names()
    assert engines.find_engine(SCHEMA).name == "article_key_facts"
    assert engines.is_supported(SCHEMA)


def test_same_shape_other_name_is_supported():
    schema = copy.deepcopy(SCHEMA)
    del schema["properties"]["summary"]
    del schema["properties"]["articles"]["items"]["properties"]["key_figures"]
    schema["required"] = ["articles"]
    assert engines.is_supported(schema)


def edited(change) -> dict:
    """The built-in schema after `change(top_level_properties, article_properties)`."""
    schema = copy.deepcopy(SCHEMA)
    change(schema["properties"], schema["properties"]["articles"]["items"]["properties"])
    return schema


@pytest.mark.parametrize("schema", [
    edited(lambda top, article: top.update(region={"type": "string"})),
    edited(lambda top, article: article.update(sentiment={"type": "string"})),
    edited(lambda top, article: top.update(summary={"type": "array", "items": {"type": "string"}})),
    edited(lambda top, article: article.update(key_figures={"type": "array", "items": {"type": "number"}})),
    edited(lambda top, article: article.update(key_figures={"type": "string"})),
    {"type": "text", "description": "A short paragraph on AI and work."},
    {"type": "object", "properties": {"companies": {"type": "array", "items": {"type": "object"}}}},
    {"type": "object", "properties": {"articles": {"type": "array", "items": {"type": "string"}}}},
    {"type": "object", "properties": {"articles": {"type": "array", "items": {
        "type": "object", "properties": {"url": {"type": "string"}}}}}},  # no headline_fact
    {"type": "object", "properties": {"articles": {"type": "array", "items": {
        "type": "object", "properties": {"url": {"type": "integer"}, "headline_fact": {"type": "string"}}}}}},
])
def test_other_shapes_use_the_generic_engine(schema):
    assert engines.find_engine(schema).name == "generic"


@pytest.mark.parametrize("schema", [
    {},
    None,
    {"type": "object"},
    {"type": "object", "properties": {}},
    {"type": "object", "properties": ["name"]},
    {"type": "array", "items": {"type": "string"}},
])
def test_malformed_schemas_are_not_supported(schema):
    assert not engines.is_supported(schema)
    assert engines.find_engine(schema) is None


def test_generic_engine_is_registered_last():
    assert engines.names()[-1] == "generic"


def test_duplicate_name_raises(registry):
    with pytest.raises(ValueError, match="already registered"):
        registry.register(ArticleKeyFactsEngine())


class _CompaniesEngine:
    """A dummy engine for a shape no built-in engine knows."""

    name = "companies_dummy"

    def supports(self, schema):
        return "companies" in (schema.get("properties") or {})

    def transform(self, request: ExaRequest, response: ExaResponse) -> ReportContent:
        return ReportContent(findings=[Finding(text=c, source=1) for c in response.output.content["companies"]])


def test_registered_dummy_engine_is_used_without_other_changes(registry):
    schema = {"type": "object", "properties": {"companies": {"type": "array", "items": {"type": "string"}}}}
    assert not registry.is_supported(schema)

    registry.register(_CompaniesEngine())

    assert registry.find_engine(schema).name == "companies_dummy"
    report = build_report(
        ExaRequest(query="Which companies?", output_schema=schema),
        ExaResponse.model_validate({"output": {"content": {"companies": ["Acme", "Globex"]}}}),
        generated_at=datetime(2026, 12, 28),
    )
    assert [f.text for f in report.content.findings] == ["Acme", "Globex"]


def test_first_registered_engine_wins(registry):
    class Greedy(_CompaniesEngine):
        name = "greedy"

        def supports(self, schema):
            return True

    registry.register(Greedy())
    assert registry.find_engine(SCHEMA).name == "article_key_facts"
