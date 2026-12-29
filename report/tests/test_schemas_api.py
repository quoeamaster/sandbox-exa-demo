"""The /schemas endpoints and the table `output_schemas` (PRD 011b)."""

import json
import sqlite3
from contextlib import closing
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app import database
from app.main import app

FIXTURES = Path(__file__).parent / "fixtures"
SCHEMA = {"type": "object", "properties": {"verdict": {"type": "string"}, "amount": {"type": "number"}}}
BODY = {"name": "funding", "description": "Größe", "recommended_mode": "deep", "schema": SCHEMA}


@pytest.fixture
def client():
    with TestClient(app) as test_client:
        yield test_client


def rows():
    with closing(sqlite3.connect(database.database_path())) as connection:
        connection.row_factory = sqlite3.Row
        return [dict(row) for row in connection.execute("SELECT * FROM output_schemas ORDER BY id")]


def test_save_list_and_get(client):
    reply = client.post("/schemas", json=BODY)
    saved = reply.json()
    assert reply.status_code == 201
    assert saved == BODY | {"id": 1, "created_at": saved["created_at"], "updated_at": None}
    assert saved["created_at"].endswith("Z")
    assert client.get("/schemas/1").json() == saved
    assert client.get("/schemas").json() == [saved]


def test_names_may_repeat_and_the_newest_is_first(client):
    ids = [client.post("/schemas", json=BODY).json()["id"] for _ in range(2)]
    assert ids == [1, 2]
    assert [entry["id"] for entry in client.get("/schemas").json()] == [2, 1]


def test_field_order_is_kept(client):
    schema = {"type": "object", "properties": {name: {"type": "string"} for name in ("z", "a", "m")}}
    client.post("/schemas", json=BODY | {"schema": schema})
    assert list(client.get("/schemas/1").json()["schema"]["properties"]) == ["z", "a", "m"]


def test_update_keeps_the_id(client):
    created = client.post("/schemas", json=BODY).json()
    other = {"name": "new", "description": "d", "recommended_mode": "auto",
             "schema": {"type": "text", "description": "short"}}
    reply = client.put("/schemas/1", json=other)
    updated = reply.json()
    assert reply.status_code == 200
    assert updated == other | {"id": 1, "created_at": created["created_at"], "updated_at": updated["updated_at"]}
    assert updated["updated_at"].endswith("Z")
    assert client.get("/schemas").json() == [updated]


def test_delete_hides_the_schema_but_keeps_its_row(client):
    client.post("/schemas", json=BODY)
    client.post("/schemas", json=BODY)
    reply = client.delete("/schemas/2")
    assert (reply.status_code, reply.content) == (204, b"")
    assert [entry["id"] for entry in client.get("/schemas").json()] == [1]
    before = rows()
    assert client.get("/schemas/2").status_code == 404
    assert client.put("/schemas/2", json=BODY).status_code == 404
    assert client.delete("/schemas/2").status_code == 404
    assert rows() == before
    assert (before[0]["deleted_at"], before[1]["deleted_at"][-1]) == (None, "Z")
    assert client.post("/schemas", json=BODY).json()["id"] == 3  # the number is not used again


@pytest.mark.parametrize("method", ["GET", "PUT", "DELETE"])
def test_unknown_id(client, method):
    reply = client.request(method, "/schemas/99", json=BODY)
    assert (reply.status_code, reply.json()) == (404, {"detail": "output schema 99 does not exist"})


def test_schemas_survive_a_restart():
    with TestClient(app) as first:
        first.post("/schemas", json=BODY)
    with TestClient(app) as second:
        assert len(second.get("/schemas").json()) == 1


def test_an_older_database_gets_the_table_and_keeps_its_reports():
    with closing(sqlite3.connect(database.database_path())) as connection, connection:
        connection.execute(database.CREATE_TABLE)
        connection.execute(
            "INSERT INTO reports (title, status, request_json, response_json, created_at)"
            " VALUES ('old', 'pending', '{}', '{}', '2026-12-01T00:00:00Z')"
        )
    with TestClient(app) as client:
        assert client.get("/schemas").json() == []
        assert client.get("/reports/1").json()["title"] == "old"


def test_a_past_report_keeps_its_schema(client):
    response = json.loads((FIXTURES / "companies.json").read_text())
    response = response.get("response", response)
    client.post("/schemas", json=BODY)
    request = {"query": "q", "schema_id": 1, "schema_name": "funding", "output_schema": SCHEMA}
    assert client.post("/reports", json={"request": request, "response": response}).status_code == 201
    client.put("/schemas/1", json=BODY | {"schema": {"type": "text", "description": "short"}})
    client.delete("/schemas/1")
    assert json.loads(client.get("/reports/1").json()["request_json"]) == request
