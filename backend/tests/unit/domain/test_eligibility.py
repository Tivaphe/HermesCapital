from datetime import UTC, datetime, timedelta

from hermes_capital.domain.instruments.eligibility import Eligibility, EligibilityStatus


def test_unknown_eligibility_is_not_an_implicit_authorization() -> None:
    eligibility = Eligibility("FR", "private", "CTO", EligibilityStatus.UNKNOWN)

    assert eligibility.is_admissible_at(datetime(2026, 1, 2, tzinfo=UTC)) is False


def test_expiring_eligibility_is_time_bounded() -> None:
    now = datetime(2026, 1, 2, tzinfo=UTC)
    eligibility = Eligibility(
        "FR",
        "private",
        "CTO",
        EligibilityStatus.ELIGIBLE,
        verified_at=now,
        valid_until=now + timedelta(days=1),
    )

    assert eligibility.is_admissible_at(now) is True
    assert eligibility.is_admissible_at(now + timedelta(days=1)) is False
