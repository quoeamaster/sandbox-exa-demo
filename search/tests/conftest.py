"""Shared fixtures: a fake Exa client and a fake report service. No test uses the network."""

import json
import os
from types import SimpleNamespace
from typing import Any

import httpx
import pytest
from exa_py.api import (
    DeepSearchOutput,
    DeepSearchOutputGrounding,
    DeepSearchOutputGroundingCitation,
)
from fastapi.testclient import TestClient

# app.main mounts the SPA from STATIC_DIR at import time. Point it at a folder that does not exist,
# so a real build (e.g. webapp/dist in the sandbox) never shadows the test's own mounts.
os.environ["STATIC_DIR"] = "/nonexistent-static-dir-for-tests"

from app.main import app, exa_factory  # noqa: E402

RESULTS = [
    SimpleNamespace(
        title="EU agrees landmark AI Act fines",
        url="https://news.example.com/eu-ai-act-fines",
        published_date="2026-11-30T09:00:00.000Z",
        author="Jane Doe",
        highlights=["Fines reach up to 7% of global turnover for prohibited AI practices."],
    ),
    SimpleNamespace(
        title="What the AI Act means for startups",
        url="https://blog.example.org/ai-act-startups",
        published_date=None,
        author=None,
        highlights=None,  # Exa may return no highlights for a page
    ),
]

ARTICLE_OUTPUT = DeepSearchOutput(
    content={
        "articles": [
            {
                "url": "https://news.example.com/eu-ai-act-fines",
                "headline_fact": "AI Act fines reach up to 7% of global turnover",
                "key_figures": ["7%", "EUR 35 million"],
            },
            {"url": "https://blog.example.org/ai-act-startups", "headline_fact": "Sandboxes for SMEs"},
        ],
        "summary": "The AI Act sets high fines and offers sandboxes to smaller companies.",
    },
    grounding=[
        DeepSearchOutputGrounding(
            field="articles[0].headline_fact",
            citations=[
                DeepSearchOutputGroundingCitation(
                    url="https://news.example.com/eu-ai-act-fines", title="EU agrees landmark AI Act fines"
                )
            ],
            confidence="high",
        )
    ],
)


class FakeExa:
    """Stands in for exa_py.Exa: records every call and returns a canned response."""

    def __init__(self, output: Any = None, error: Exception | None = None) -> None:
        self.calls: list[tuple[str, dict[str, Any]]] = []
        self.output = output
        self.error = error

    def search(self, query: str, **kwargs: Any) -> SimpleNamespace:
        self.calls.append((query, kwargs))
        if self.error is not None:
            raise self.error
        output = self.output if "output_schema" in kwargs else None
        return SimpleNamespace(request_id="req_fake_123", results=RESULTS, output=output)


class FakeReport:
    """Stands in for the report service: records every call and returns a canned answer."""

    def __init__(self) -> None:
        self.calls: list[tuple[str, dict[str, Any]]] = []
        self.urls: list[str] = []
        self.reply = httpx.Response(201, json={"report_id": 12})
        self.error: Exception | None = None

    def post(self, url: str, json: Any, **_: Any) -> httpx.Response:
        self.urls.append(url)
        self.calls.append((httpx.URL(url).path, _as_sent(json)))
        return self._answer("POST", url)

    def get(self, url: str, **_: Any) -> httpx.Response:
        self.urls.append(url)
        self.calls.append((httpx.URL(url).path, None))
        return self._answer("GET", url)

    def _answer(self, method: str, url: str) -> httpx.Response:
        if self.error is not None:
            raise self.error
        self.reply.request = httpx.Request(method, url)
        return self.reply


def _as_sent(body: Any) -> Any:
    """Fails, like httpx, if the body cannot be written as JSON."""
    return json.loads(json.dumps(body, allow_nan=False))


@pytest.fixture(autouse=True)
def fake_report(monkeypatch) -> FakeReport:
    """Used by every test, so none can reach a running report service."""
    monkeypatch.delenv("REPORT_URL", raising=False)
    fake = FakeReport()
    monkeypatch.setattr(httpx, "post", fake.post)
    monkeypatch.setattr(httpx, "get", fake.get)
    return fake


@pytest.fixture
def fake_exa() -> FakeExa:
    return FakeExa(output=ARTICLE_OUTPUT)


@pytest.fixture
def client(fake_exa: FakeExa):
    app.dependency_overrides[exa_factory] = lambda: (lambda: fake_exa)
    yield TestClient(app)
    app.dependency_overrides.clear()
