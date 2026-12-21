import json
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).parents[4]
CONTRACT_DIR = PROJECT_ROOT / "docs" / "contracts"
FIXTURE_DIR = PROJECT_ROOT / "fixtures" / "contracts"


def test_m04_contract_schemas_and_examples_are_valid_json() -> None:
    pairs = (
        ("m04_order_submission.schema.json", "m04_order_submission.json"),
        ("m04_market_observation.schema.json", "m04_market_observation.json"),
        ("m04_execution_event.schema.json", "m04_execution_event.json"),
    )
    for schema_name, example_name in pairs:
        schema = json.loads((CONTRACT_DIR / schema_name).read_text(encoding="utf-8"))
        example = json.loads((FIXTURE_DIR / example_name).read_text(encoding="utf-8"))
        assert schema["$schema"] == "https://json-schema.org/draft/2020-12/schema"
        assert example["contract_version"].endswith(".v1")


def test_m04_contract_examples_keep_financial_values_as_strings() -> None:
    def visit(value: Any, key: str | None = None) -> None:
        if isinstance(value, dict):
            for child_key, child_value in value.items():
                visit(child_value, child_key)
        elif isinstance(value, list):
            for child_value in value:
                visit(child_value, key)
        elif key in {
            "quantity",
            "reservation_price",
            "limit_price",
            "bid",
            "ask",
            "spread",
            "filled_quantity",
            "executed_unit_price",
            "reference_price",
            "gross_consideration",
            "commission",
            "slippage_ratio",
        }:
            assert value is None or isinstance(value, str)

    for path in FIXTURE_DIR.glob("m04_*.json"):
        visit(json.loads(path.read_text(encoding="utf-8")))
