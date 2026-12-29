# search

REST API: `/search`, `/schemas`, `/reports` and `/health`. It also serves the built webapp.

## Output schemas

`GET /schemas` lists the built-in schemas (`"id": null`, defined in `app/output_schemas.py`) and the saved ones, which
`report` keeps in `reports.db`. So `report` must be running, and `EXA_API_KEY` set; none of these calls uses Exa credits.

```bash
# save: 201, the answer holds the new id
curl -X POST localhost:8000/schemas -H "Content-Type: application/json" -d '{
  "name": "company_funding", "description": "Funding per company", "recommended_mode": "deep",
  "schema": { "type": "object", "properties": { "verdict": { "type": "string" } } } }'

curl localhost:8000/schemas                 # list
curl -X PUT localhost:8000/schemas/1 -H "Content-Type: application/json" -d '{
  "name": "company_funding", "description": "Changed", "schema": { "type": "text", "description": "A summary" } }'
curl -i -X DELETE localhost:8000/schemas/1  # 204; soft delete, past reports are kept
```

`PUT` replaces everything: a `recommended_mode` that is left out becomes `auto`.

To search with a saved schema, send its number (**this uses Exa credits**):

```bash
curl -X POST localhost:8000/search -H "Content-Type: application/json" -d '{"query": "AI startups", "schema_id": 1}'
```

At most one of `schema_id` (saved), `schema_name` (built-in) and `output_schema` (inline) may be sent.
