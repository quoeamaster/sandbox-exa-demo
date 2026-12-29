import pytest

from app import output_schemas
from app.output_schemas import OutputSchemaDef, validate_for_saving, validate_output_schema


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
        (obj(a={"type": "object", "properties": ["x"]}), '"properties" of output schema object "a"'),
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


def items(**props):
    return {"type": "array", "items": obj(**props)}


@pytest.mark.parametrize(
    "schema",
    [
        output_schemas.ARTICLE_KEY_FACTS.schema,
        {"type": "text", "description": "a short summary"},
        obj(a={"type": "integer"}, b={"type": "boolean"}, c={"type": "number"}, d=obj(e={"type": "string"})),
    ],
)
def test_schemas_that_may_be_saved(schema):
    validate_for_saving(schema)


@pytest.mark.parametrize(
    ("schema", "message"),
    [
        (obj(**{f"f{i}": {"type": "string"} for i in range(11)}), "maximum is 10"),
        (obj(a=items(b=obj(c={"type": "string"}))), "nested too deep"),
        (obj(articles=items(price={"type": "strng"})), r'"articles\[\]\.price" is "strng"'),
        (obj(a={"description": "no type"}), 'type of "a" is null'),
        (obj(a={"type": ["string", "null"]}), 'type of "a"'),
        (obj(a={"type": "array", "items": {}}), r'type of "a\[\]"'),
        (obj(a=obj()), 'object "a" needs non-empty "properties"'),
        (obj(a={"type": "object"}), 'object "a" needs non-empty "properties"'),
        (obj(a={"type": "array", "items": {"type": "array", "items": {"type": "string"}}}), "another list"),
        (obj(a={"type": "string"}) | {"required": ["b"]}, 'output schema names "b"'),
        (obj(a=obj(b={"type": "string"}) | {"required": ["c"]}), 'object "a" names "c"'),
        (obj(a={"type": "string"}) | {"required": "a"}, "must be a list"),
        (obj(a={"type": "string"}) | {"required": [["a"]]}, '"required" of output schema'),
        (obj(a={"type": "string", "description": "x" * 20_000}), "maximum is 20000"),
        (obj(a={"type": "number", "maximum": float("nan")}), "not valid JSON"),
    ],
)
def test_schemas_that_may_not_be_saved(schema, message):
    with pytest.raises(ValueError, match=message):
        validate_for_saving(schema)


def test_the_extra_checks_apply_to_saving_only():
    validate_output_schema(obj(a={"type": "strng"}, b={"type": "object"}))
