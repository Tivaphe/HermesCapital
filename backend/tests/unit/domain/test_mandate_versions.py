from datetime import timedelta

from hermes_capital.domain.policies import InvestmentMandate, InvestmentStyle

from .conftest import REFERENCE_TIME, business_id


def test_mandate_versions_preserve_previous_reference() -> None:
    first = InvestmentMandate(
        business_id("MANDATE", 950),
        1,
        REFERENCE_TIME,
        "owner",
        "Initial objective",
        philosophy=InvestmentStyle.AUTONOMOUS
        if hasattr(InvestmentStyle, "AUTONOMOUS")
        else InvestmentStyle.OPPORTUNISTIC,
    )
    second = InvestmentMandate(
        business_id("MANDATE", 951),
        2,
        REFERENCE_TIME + timedelta(days=30),
        "owner",
        "Revised objective",
        previous_mandate_id=first.mandate_id,
        change_reason="review",
    )

    assert first.objective == "Initial objective"
    assert second.previous_mandate_id == first.mandate_id
