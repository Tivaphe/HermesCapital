from uuid import UUID

import pytest

from hermes_capital.core.identifiers import new_identifier, new_uuid


def test_uuid_is_valid() -> None:
    UUID(str(new_uuid()))


def test_identifier_prefix_is_human_readable() -> None:
    identifier = new_identifier("session")

    assert identifier.startswith("SESSION-")
    UUID(identifier.removeprefix("SESSION-"))


def test_empty_prefix_is_rejected() -> None:
    with pytest.raises(ValueError):
        new_identifier(" ")
