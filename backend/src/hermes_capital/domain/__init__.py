"""Pure financial domain models for Hermes Capital.

This package intentionally does not import SQLAlchemy, Pydantic, FastAPI,
market-data providers, Hermes Agent or Strata.
"""

from hermes_capital.domain.money import Money

__all__ = ["Money"]
