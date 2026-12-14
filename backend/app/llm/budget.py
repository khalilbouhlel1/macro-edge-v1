"""Per-run call and token budgets."""

from __future__ import annotations

from dataclasses import dataclass

from app.llm.errors import BudgetExceeded


@dataclass
class RunBudget:
    max_calls: int
    max_tokens: int
    calls: int = 0
    tokens: int = 0

    @property
    def exhausted(self) -> bool:
        return self.calls >= self.max_calls or self.tokens >= self.max_tokens

    def charge_call(self) -> None:
        if self.calls >= self.max_calls or self.tokens >= self.max_tokens:
            raise BudgetExceeded(
                f"run budget spent ({self.calls}/{self.max_calls} calls, "
                f"{self.tokens}/{self.max_tokens} tokens)"
            )
        self.calls += 1

    def charge_tokens(self, amount: int) -> None:
        # Never raises: a completed report is kept, the next call is refused.
        self.tokens += amount
