from __future__ import annotations

from datetime import UTC, datetime, timedelta
from decimal import Decimal
from types import SimpleNamespace
from uuid import uuid4

import pytest

from app.evidence.aliases import AliasError, EvidenceAliases, alias_for_index
from app.evidence.extraction import draft_from_event, draft_from_news, draft_from_observation
from app.evidence.ranking import EVIDENCE_PROMPT_LIMIT, rank_evidence
from app.evidence.verification import (
    EvidenceVerificationError,
    VerificationStatus,
    verify_evidence,
)
from app.models import DataSource, EconomicEvent, EconomicObservation, NewsArticle

NOW = datetime(2026, 12, 14, 12, 0, tzinfo=UTC)


def evidence_item(**overrides):
    values = {
        "id": uuid4(),
        "evidence_type": "news",
        "quality": "valid",
        "observed_at": NOW,
        "source_url": "https://example.test/source",
        "retrieved_at": NOW,
        "verification_status": "unverified",
    }
    values.update(overrides)
    return SimpleNamespace(**values)


def source() -> DataSource:
    return DataSource(
        id=uuid4(), name="test_source", kind="news_rss", base_url="https://example.test"
    )


# --- extraction drafts -------------------------------------------------------


def test_news_draft_keeps_quality_label_and_provenance() -> None:
    origin = source()
    article = NewsArticle(
        id=uuid4(),
        source_id=origin.id,
        title="Fed holds rates",
        url="https://example.test/story",
        published_at=NOW - timedelta(hours=1),
        observed_at=NOW,
        retrieved_at=NOW,
        validation_status="stale",
        content_hash="a" * 64,
    )

    draft = draft_from_news(article, source=origin)

    assert draft.quality == "stale"
    assert draft.source_url == "https://example.test/story"
    assert draft.observed_at == NOW
    assert draft.retrieved_at == NOW
    assert draft.published_at == NOW - timedelta(hours=1)


def test_suspect_event_draft_uses_source_url_and_keeps_label() -> None:
    origin = source()
    event = EconomicEvent(
        id=uuid4(),
        source_id=origin.id,
        event_name="CPI",
        currency="USD",
        scheduled_at=NOW,
        importance="high",
        actual=Decimal("3.2"),
        forecast=Decimal("3.0"),
        retrieved_at=NOW,
        validation_status="suspect",
        content_hash="b" * 64,
    )

    draft = draft_from_event(event, source=origin)

    assert draft.quality == "suspect"
    assert draft.source_url == origin.base_url
    assert "actual 3.2" in draft.statement
    assert "forecast 3.0" in draft.statement


def test_observation_draft_resolves_source_url() -> None:
    origin = source()
    observation = EconomicObservation(
        id=uuid4(),
        source_id=origin.id,
        series_id=None,
        period_at=NOW,
        retrieved_at=NOW,
        value=Decimal("4.1"),
        unit="percent",
        validation_status="valid",
        content_hash="c" * 64,
    )

    draft = draft_from_observation(observation, source=origin, series=None)

    assert draft.source_url == origin.base_url
    assert draft.observed_at == NOW
    assert draft.retrieved_at == NOW


def test_draft_content_hash_is_stable_and_content_addressed() -> None:
    origin = source()
    article = NewsArticle(
        id=uuid4(),
        source_id=origin.id,
        title="Fed holds rates",
        url="https://example.test/story",
        observed_at=NOW,
        retrieved_at=NOW,
        validation_status="valid",
        content_hash="a" * 64,
    )
    assert draft_from_news(article, source=origin).content_hash == (
        draft_from_news(article, source=origin).content_hash
    )
    first_hash = draft_from_news(article, source=origin).content_hash
    article.title = "Fed cuts rates"
    assert draft_from_news(article, source=origin).content_hash != first_hash


# --- alias mapping -----------------------------------------------------------


def test_alias_mapping_round_trip() -> None:
    first, second = uuid4(), uuid4()
    aliases = EvidenceAliases.from_evidence_ids([first, second])

    assert aliases.resolve("ev_001") == first
    assert aliases.resolve("ev_002") == second
    assert aliases.alias_of(second) == "ev_002"
    assert aliases.aliases() == ("ev_001", "ev_002")
    assert alias_for_index(1234) == "ev_1234"


def test_alias_mapper_rejects_unknown_alias() -> None:
    aliases = EvidenceAliases.from_evidence_ids([uuid4()])
    with pytest.raises(AliasError, match="Unknown evidence alias 'ev_999'"):
        aliases.resolve("ev_999")


def test_alias_mapper_rejects_malformed_and_duplicate_aliases() -> None:
    aliases = EvidenceAliases()
    with pytest.raises(AliasError, match="Malformed"):
        aliases.add("1", uuid4())
    evidence_id = uuid4()
    aliases.add("ev_001", evidence_id)
    with pytest.raises(AliasError, match="Duplicate"):
        aliases.add("ev_001", uuid4())
    with pytest.raises(AliasError, match="Duplicate"):
        aliases.add("ev_002", evidence_id)


# --- ranking -----------------------------------------------------------------


def test_ranker_returns_at_most_20_items() -> None:
    items = [evidence_item(observed_at=NOW + timedelta(minutes=index)) for index in range(30)]

    assert len(rank_evidence(items)) == EVIDENCE_PROMPT_LIMIT == 20
    assert len(rank_evidence(items, limit=50)) == 20
    assert rank_evidence(items, limit=0) == []


def test_ranker_orders_by_quality_then_type_then_recency() -> None:
    news = evidence_item(evidence_type="news", observed_at=NOW)
    stale_event = evidence_item(evidence_type="economic_event", quality="stale", observed_at=NOW)
    older_event = evidence_item(
        evidence_type="economic_event", observed_at=NOW - timedelta(hours=2)
    )
    newest_event = evidence_item(evidence_type="economic_event", observed_at=NOW)

    assert rank_evidence([news, stale_event, older_event, newest_event]) == [
        newest_event,
        older_event,
        news,
        stale_event,
    ]


# --- verification ------------------------------------------------------------


def test_rejected_evidence_cannot_be_marked_verified() -> None:
    rejected = evidence_item(verification_status="rejected")
    with pytest.raises(EvidenceVerificationError, match="cannot be re-verified"):
        verify_evidence(rejected, passed=True)
    assert rejected.verification_status == "rejected"


def test_evidence_without_provenance_is_rejected_not_verified() -> None:
    broken = evidence_item(source_url="")
    assert verify_evidence(broken, passed=True) is VerificationStatus.REJECTED
    assert broken.verification_status == "rejected"


def test_passed_verification_marks_verified() -> None:
    good = evidence_item()
    assert verify_evidence(good, passed=True) is VerificationStatus.VERIFIED
    assert good.verification_status == "verified"


def test_failed_verification_rejects() -> None:
    item = evidence_item()
    assert (
        verify_evidence(item, passed=False, reason="number not in evidence")
        is VerificationStatus.REJECTED
    )
    assert item.verification_status == "rejected"


def test_quality_label_is_not_changed_by_verification() -> None:
    stale = evidence_item(quality="stale")
    verify_evidence(stale, passed=True)
    assert stale.quality == "stale"
    assert stale.verification_status == "verified"
