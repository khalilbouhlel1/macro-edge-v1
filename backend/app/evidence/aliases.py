"""Per-run alias mapping: ev_001 -> evidence UUID.

Agents only ever see aliases, so an invented alias is rejected here instead of
reaching the evidence store.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from uuid import UUID

ALIAS_PATTERN = re.compile(r"^ev_\d{3,}$")


class AliasError(Exception):
    """An alias is unknown or malformed; the message is safe to show."""


def alias_for_index(index: int) -> str:
    """1-based index -> ev_001 (4+ digits past 999)."""
    return f"ev_{index:03d}"


@dataclass
class EvidenceAliases:
    _aliases: dict[str, UUID] = field(default_factory=dict)
    _reverse: dict[UUID, str] = field(default_factory=dict)

    @classmethod
    def from_evidence_ids(cls, evidence_ids: list[UUID]) -> EvidenceAliases:
        mapping = cls()
        for index, evidence_id in enumerate(evidence_ids, start=1):
            mapping.add(alias_for_index(index), evidence_id)
        return mapping

    def add(self, alias: str, evidence_id: UUID) -> None:
        if not ALIAS_PATTERN.match(alias):
            raise AliasError(f"Malformed evidence alias '{alias}'")
        if alias in self._aliases or evidence_id in self._reverse:
            raise AliasError(f"Duplicate evidence alias or id for '{alias}'")
        self._aliases[alias] = evidence_id
        self._reverse[evidence_id] = alias

    def resolve(self, alias: str) -> UUID:
        try:
            return self._aliases[alias]
        except KeyError:
            raise AliasError(f"Unknown evidence alias '{alias}'") from None

    def alias_of(self, evidence_id: UUID) -> str | None:
        return self._reverse.get(evidence_id)

    def aliases(self) -> tuple[str, ...]:
        return tuple(self._aliases)
