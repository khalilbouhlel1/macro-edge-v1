"""LLM error types. Messages are safe to log and show."""

from __future__ import annotations


class LLMError(Exception):
    pass


class ProviderError(LLMError):
    """The provider returned an unusable response."""

    def __init__(self, message: str, *, status_code: int | None = None) -> None:
        super().__init__(message)
        self.status_code = status_code


class RateLimited(ProviderError):
    def __init__(self, message: str = "rate limited", *, retry_after: float | None = None) -> None:
        super().__init__(message, status_code=429)
        self.retry_after = retry_after


class ModelUnavailable(ProviderError):
    """The route's model no longer exists at the provider."""


class RouteExhausted(LLMError):
    """Every route for an agent failed or was disabled."""


class BudgetExceeded(LLMError):
    """The per-run call or token budget is spent."""


class StructuredOutputError(LLMError):
    """The model output could not be parsed into the contract after repairs."""
