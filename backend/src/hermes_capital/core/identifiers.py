"""Identifier generation helpers."""

from __future__ import annotations

from uuid import UUID, uuid4


def new_uuid() -> UUID:
    """Return a fresh UUID4 value."""

    return uuid4()


def new_identifier(prefix: str | None = None) -> str:
    """Return a UUID string, optionally prefixed for human-facing references."""

    identifier = str(new_uuid())
    if prefix is None:
        return identifier

    normalized = prefix.strip().upper().replace(" ", "-")
    if not normalized:
        raise ValueError("Identifier prefix cannot be empty")
    return f"{normalized}-{identifier}"
