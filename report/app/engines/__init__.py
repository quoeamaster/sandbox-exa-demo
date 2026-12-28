"""Transformation engines: turn an Exa response into `ReportContent`, chosen by the outputSchema's shape.

An engine matches on the schema's **shape**, not its name, so a user-created schema with an unknown
name works as soon as an engine supports its shape. Each schema resolves to the first registered
engine that supports it.

To add an engine: write a class with `name`, `supports(schema)` and `transform(request, response)`,
then add one `register(...)` call at the bottom of this module. Nothing else changes.
"""

from typing import Any, Protocol

from app.engines.article_key_facts import ArticleKeyFactsEngine
from app.models import ExaRequest, ExaResponse, ReportContent


class TransformationEngine(Protocol):
    name: str

    def supports(self, schema: dict[str, Any]) -> bool: ...

    def transform(self, request: ExaRequest, response: ExaResponse) -> ReportContent: ...


_REGISTRY: list[TransformationEngine] = []


def register(engine: TransformationEngine) -> TransformationEngine:
    """Add `engine` to the registry. A duplicate name raises ValueError.
    
    returns the engine for convenience, so you can do `engine = register(MyEngine())`
    """
    if any(existing.name == engine.name for existing in _REGISTRY):
        raise ValueError(f'transformation engine "{engine.name}" is already registered')
    _REGISTRY.append(engine)
    return engine


def find_engine(schema: dict[str, Any] | None) -> TransformationEngine | None:
    """The first registered engine that supports `schema`, else None.
    This fn never raises, it returns either None OR a TransformationEngine that supports the schema.
    """
    if not isinstance(schema, dict):
        return None
    return next((engine for engine in _REGISTRY if engine.supports(schema)), None)


def is_supported(schema: dict[str, Any] | None) -> bool:
    return find_engine(schema) is not None


def names() -> list[str]:
    '''Return the names of all registered engines, in registration order.'''
    return [engine.name for engine in _REGISTRY]


# ---- registered engines ------------------------------------------------------------------------

register(ArticleKeyFactsEngine())
