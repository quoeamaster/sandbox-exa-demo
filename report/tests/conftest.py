import pytest


@pytest.fixture(autouse=True)
def reports_dir(tmp_path, monkeypatch):
    """Every test gets its own report repository, never the real /reports."""
    path = tmp_path / "reports"
    path.mkdir()
    monkeypatch.setenv("REPORTS_DIR", str(path))
    return path
