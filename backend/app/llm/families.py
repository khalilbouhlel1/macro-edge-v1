"""Model families: used by the rule that the contrarian differs from specialists.

A provider serves its own family; an aggregator (OpenRouter) serves other
families, named by the model's prefix (``z-ai/glm-5.3:free`` is the z-ai family).
"""

from __future__ import annotations

AGGREGATORS = frozenset({"openrouter"})


def model_family(provider: str, model: str) -> str:
    if provider.lower() in AGGREGATORS and "/" in model:
        return model.split("/")[0].lstrip("~").lower()
    return provider.lower()
