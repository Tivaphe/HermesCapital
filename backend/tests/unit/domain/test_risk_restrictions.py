from hermes_capital.domain.policies import AbsoluteRestrictions


def test_absolute_restrictions_keep_v1_paper_boundary() -> None:
    restrictions = AbsoluteRestrictions()

    assert restrictions.paper_only is True
    assert restrictions.margin is False
    assert restrictions.direct_short_selling is False
