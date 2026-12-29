import pytest
from pydantic import ValidationError

from app.models import SearchRequest

SCHEMA = {"type": "object", "properties": {"summary": {"type": "string"}}}


def test_defaults_to_auto():
    req = SearchRequest(query="latest AI chips")
    assert req.mode == "auto"
    assert req.resolved_schema() is None


@pytest.mark.parametrize("mode", ["auto", "deep"])
def test_supported_modes(mode):
    assert SearchRequest(query="q", mode=mode).mode == mode


@pytest.mark.parametrize("mode", ["lite", "fast", "deep-lite", "instant", "neural", ""])
def test_unsupported_modes_rejected(mode):
    with pytest.raises(ValidationError):
        SearchRequest(query="q", mode=mode)


@pytest.mark.parametrize("query", ["", "x" * 2001])
def test_query_length(query):
    with pytest.raises(ValidationError):
        SearchRequest(query=query)


def test_unknown_field_rejected():
    with pytest.raises(ValidationError, match="extra"):
        SearchRequest.model_validate({"query": "q", "num_results": 5})


def test_text_output_schema_is_normalized():
    req = SearchRequest(query="q", output_schema="A two-sentence summary")
    assert req.resolved_schema() == {"type": "text", "description": "A two-sentence summary"}


def test_object_output_schema_kept_as_is():
    assert SearchRequest(query="q", output_schema=SCHEMA).resolved_schema() == SCHEMA


@pytest.mark.parametrize("schema", ["   ", {"type": "object"}, {"type": "object", "properties": {"t": {"type": "array"}}}])
def test_invalid_output_schema_rejected(schema):
    with pytest.raises(ValidationError):
        SearchRequest(query="q", output_schema=schema)


def test_schema_name_resolves_from_repository():
    req = SearchRequest(query="q", schema_name="article_key_facts")
    assert req.resolved_schema()["properties"].keys() == {"articles", "summary"}


def test_unknown_schema_name_rejected():
    with pytest.raises(ValidationError, match="unknown schema_name"):
        SearchRequest(query="q", schema_name="nope")


def test_output_schema_and_schema_name_are_exclusive():
    with pytest.raises(ValidationError, match="only one of"):
        SearchRequest(query="q", output_schema=SCHEMA, schema_name="article_key_facts")


def test_system_prompt_needs_a_schema():
    with pytest.raises(ValidationError, match="system_prompt"):
        SearchRequest(query="q", system_prompt="only primary sources")
    assert SearchRequest(query="q", system_prompt="s", output_schema="summary").system_prompt == "s"
    assert SearchRequest(query="q", system_prompt="s", schema_name="article_key_facts").system_prompt == "s"


def test_additional_queries_deep_only():
    with pytest.raises(ValidationError, match="deep"):
        SearchRequest(query="q", additional_queries=["q2"])
    assert SearchRequest(query="q", mode="deep", additional_queries=["q2"]).additional_queries == ["q2"]


@pytest.mark.parametrize("queries", [[], ["a"] * 6, [""]])
def test_additional_queries_limits(queries):
    with pytest.raises(ValidationError):
        SearchRequest(query="q", mode="deep", additional_queries=queries)


def test_objective_length():
    assert SearchRequest(query="q", objective="o" * 4096).objective
    with pytest.raises(ValidationError):
        SearchRequest(query="q", objective="o" * 4097)
