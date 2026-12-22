"""SPA fallback: clean-URL routes return index.html; assets and API routes are unaffected."""

from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.main import app as main_app
from app.spa import is_client_route, mount_spa

INDEX = "<!doctype html><title>spa</title>"


@pytest.fixture
def static_dir(tmp_path: Path) -> Path:
    (tmp_path / "index.html").write_text(INDEX)
    (tmp_path / "assets").mkdir()
    (tmp_path / "assets" / "app.js").write_text("console.log('spa')")
    return tmp_path


@pytest.fixture
def spa_client(static_dir: Path):
    app = FastAPI()
    assert mount_spa(app, static_dir) is True
    return TestClient(app)


@pytest.fixture
def main_client_with_spa(static_dir: Path, client):
    """The real search app with the SPA mounted last (as in production); unmounted afterwards."""
    routes_before = list(main_app.router.routes)
    mount_spa(main_app, static_dir)
    yield client
    main_app.router.routes[:] = routes_before


def test_existing_file_is_served(spa_client):
    res = spa_client.get("/assets/app.js")
    assert res.status_code == 200
    assert res.text == "console.log('spa')"


@pytest.mark.parametrize("path", ["/", "/create", "/a/b", "/create/"])
def test_client_routes_return_index(spa_client, path):
    res = spa_client.get(path)
    assert res.status_code == 200
    assert res.text == INDEX
    assert res.headers["content-type"].startswith("text/html")


@pytest.mark.parametrize("path", ["/missing.js", "/assets/missing.css", "/favicon.ico"])
def test_missing_asset_stays_404(spa_client, path):
    assert spa_client.get(path).status_code == 404


def test_missing_dir_is_not_mounted(tmp_path: Path):
    app = FastAPI()
    assert mount_spa(app, tmp_path / "does-not-exist") is False
    assert TestClient(app).get("/create").status_code == 404


@pytest.mark.parametrize(
    ("path", "expected"),
    [("create", True), ("a/b", True), ("", True), ("app.js", False), ("assets/x.css", False)],
)
def test_is_client_route(path, expected):
    assert is_client_route(path) is expected


def test_api_routes_are_not_shadowed(main_client_with_spa, fake_exa):
    client = main_client_with_spa
    assert client.get("/health").json() == {"status": "ok"}
    res = client.post("/search", json={"query": "q"})
    assert res.status_code == 200
    assert res.json()["request_id"] == "req_fake_123"
    assert client.get("/create").text == INDEX  # the SPA still answers its own routes
