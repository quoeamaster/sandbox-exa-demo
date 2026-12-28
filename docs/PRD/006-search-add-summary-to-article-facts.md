# 006 · search · Add summary to article facts

- **Service:** `search` (Python 3.13)
- **Status:** Draft, awaiting approval
- **Type:** single PRD (one PR, 1 source file + tests)
- **Priority:** before `005b`, which reads the new field

## Goal

Exa writes the report's summary as part of the search we already make, so the report needs no LLM of its
own, no second API key and no second bill.

## Scope

**In**
- A `summary` text property in the `article_key_facts` output schema.
- Updated tests.

**Out**
- Webapp changes: the schema preview and JSON viewer show the new field by themselves.
- Exa's `contents.summary` option: a different feature (one summary per page) that costs extra.
- Enforcing the word limit in code.

## Change

In `search/app/output_schemas.py`, after `articles`:

```python
"summary": {
    "type": "string",
    "description": "Summary of the findings across all articles, in plain prose, at most 500 words.",
},
...
"required": ["articles", "summary"],
```

- The schema's own `description` (shown in the webapp dropdown) also mentions the summary.
- **The instruction lives in the schema, not in the system prompt**, so every search with this schema gets a
  summary and nobody has to remember to type the line.
- The extractor stays as is: `extracted` holds the article rows; the summary is at `output.content.summary`.
- The schema then has 5 properties in total; Exa allows 10, nested ones included.

## Cost

| | price per search (up to 10 results) | searches covered by the free $10 a month |
|---|---|---|
| `auto` | $0.007 | about 1,400 |
| `deep` | $0.012 | about 830 |

From exa.ai/pricing, 2026-12-27; the search counts are our arithmetic. Exa lists no extra charge for
`outputSchema`, but does not state outright that it is free: check the usage page after the manual test.

## Acceptance criteria

- `GET /schemas` returns the schema with `summary`, listed as required.
- A search with `schema_name: "article_key_facts"` sends the new schema to Exa and returns
  `output.content.summary` (tested with the fake Exa client).
- `uv run pytest` passes; no test calls Exa.
- **Manual test by the owner**, in the webapp, once per mode, with no summary line in the system prompt:
  `summary` is filled, reads well and is about 500 words or less; articles and key figures are as good as before.
  Save the responses as new samples for 005b.

## Risk

- Exa's docs show property descriptions but do not promise that they steer the text. If the manual test gives
  a poor or overlong summary, add the instruction to the system prompt too.

## Open questions

- None.
