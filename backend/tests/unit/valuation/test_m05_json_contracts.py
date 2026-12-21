import json
from pathlib import Path

CONTRACT_DIR = Path(__file__).parents[4] / "docs" / "contracts"
FIXTURE_DIR = Path(__file__).parents[4] / "fixtures" / "contracts"


def test_m05_contract_schemas_and_fixtures_are_versioned_and_json() -> None:
    pairs = (
        ("m05_valuation_query.schema.json", "m05_valuation_query.json", "m05.valuation-query.v1"),
        (
            "m05_valuation_result.schema.json",
            "m05_valuation_result.json",
            "m05.valuation-result.v1",
        ),
    )
    for schema_name, fixture_name, version in pairs:
        schema = json.loads((CONTRACT_DIR / schema_name).read_text(encoding="utf-8"))
        fixture = json.loads((FIXTURE_DIR / fixture_name).read_text(encoding="utf-8"))
        assert schema["$schema"] == "https://json-schema.org/draft/2020-12/schema"
        assert schema["properties"]["contract_version"]["const"] == version
        assert fixture["contract_version"] == version


def test_m05_missing_value_fixture_keeps_null_distinct_from_zero() -> None:
    fixture = json.loads((FIXTURE_DIR / "m05_valuation_result.json").read_text(encoding="utf-8"))

    assert fixture["nav"] is None
    assert fixture["cash_settled"]["amount"] != "0"
    assert fixture["simple_return"] is None
