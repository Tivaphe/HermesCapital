import pytest

from hermes_capital.domain.instruments import TradingVenue

from .conftest import business_id


def test_venue_requires_valid_iana_timezone_and_mic() -> None:
    venue = TradingVenue(business_id("VENUE", 99), "Synthetic venue", "XABC", "Europe/Paris", "fr")

    assert venue.mic == "XABC"
    assert venue.country_code == "FR"

    with pytest.raises(ValueError):
        TradingVenue(business_id("VENUE", 100), "Bad", "BAD", "Europe/Paris")
    with pytest.raises(ValueError):
        TradingVenue(business_id("VENUE", 101), "Bad", "XBAD", "Not/AZone")
