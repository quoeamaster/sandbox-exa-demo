import pytest

from app import output_schemas
from app.output_schemas import OutputSchemaDef, validate_output_schema


def obj(**props):
    return {"type": "object", "properties": props}


def test_sample_schema_is_registered():
    assert "article_key_facts" in output_schemas.names()
    assert output_schemas.get("article_key_facts").extractor is not None


def test_get_unknown_name_lists_known_names():
    with pytest.raises(KeyError, match="article_key_facts"):
        output_schemas.get("nope")


def test_register_rejects_duplicates_and_invalid_schemas():
    with pytest.raises(ValueError, match="already registered"):
        output_schemas.register(OutputSchemaDef("article_key_facts", "dup", obj(a={"type": "string"})))
    with pytest.raises(ValueError):
        output_schemas.register(OutputSchemaDef("bad_one", "bad", {"type": "object"}))
    assert "bad_one" not in output_schemas.names()


@pytest.mark.parametrize(
    "schema",
    [
        {"type": "text", "description": "a short summary"},
        obj(summary={"type": "string"}),
        obj(items={"type": "array", "items": obj(name={"type": "string"})}),
        obj(**{f"f{i}": {"type": "string"} for i in range(10)}),
    ],
)
def test_valid_schemas(schema):
    validate_output_schema(schema)


@pytest.mark.parametrize(
    ("schema", "message"),
    [
        ({"type": "text"}, "description"),
        ({"type": "text", "description": "  "}, "description"),
        ({"type": "array"}, '"object" or "text"'),
        ({}, '"object" or "text"'),
        ({"type": "object"}, "properties"),
        (obj(), "properties"),
        (obj(**{f"f{i}": {"type": "string"} for i in range(11)}), "maximum is 10"),
        (obj(tags={"type": "array"}), "items"),
        (obj(a=obj(b=obj(c={"type": "string"}))), "nested too deep"),
        (obj(a={"type": "array", "items": obj(b=obj(c={"type": "string"}))}), "nested too deep"),
        (obj(a="string"), "must be an object"),
    ],
)
def test_invalid_schemas(schema, message):
    with pytest.raises(ValueError, match=message):
        validate_output_schema(schema)


def test_article_extractor_flattens_rows_and_skips_bad_items():
    extract = output_schemas.get("article_key_facts").extractor
    content = {
        "articles": [
            {"url": "https://a.example", "headline_fact": "A", "key_figures": ["1"]},
            {"url": "https://b.example", "headline_fact": "B"},
            {"headline_fact": "no url"},
            "not an article",
        ]
    }
    assert extract(content) == {
        "rows": [
            {"url": "https://a.example", "headline_fact": "A", "key_figures": ["1"]},
            {"url": "https://b.example", "headline_fact": "B", "key_figures": []},
        ]
    }


def test_article_extractor_handles_text_content():
    assert output_schemas.get("article_key_facts").extractor("plain text") == {"rows": []}
