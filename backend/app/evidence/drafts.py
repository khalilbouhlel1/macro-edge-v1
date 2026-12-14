"""Evidence drafts: the normalized shape produced by extraction and features."""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from datetime import UTC, datetime
from uuid import UUID


@dataclass(frozen=True)
class EvidenceDraft:
    """One evidence item before it is stored.

    Provenance is mandatory: a source row, a resolvable source URL and the
    observation/retrieval timestamps. ``quality`` carries the ingestion label
    (valid, stale, suspect, incomplete) so it survives into the evidence record.
    """

    source_id: UUID
    evidence_type: str
    statement: str
    source_url: str
    observed_at: datetime
    retrieved_at: datetime
    quality: str
    published_at: datetime | None = None
    raw_event_id: UUID | None = None
    series_id: UUID | None = None
    feature_key: str | None = None

    @property
    def content_hash(self) -> str:
        canonical = json.dumps(
            {
                "evidence_type": self.evidence_type,
                "feature_key": self.feature_key,
                "statement": self.statement,
                "observed_at": self.observed_at.astimezone(UTC).isoformat(),
            },
            sort_keys=True,
            separators=(",", ":"),
        )
        return hashlib.sha256(canonical.encode("utf-8")).hexdigest()
