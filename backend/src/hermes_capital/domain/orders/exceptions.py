"""Pure order-domain errors."""

from __future__ import annotations

from hermes_capital.domain.common.exceptions import DomainError


class OrderDomainError(DomainError):
    """Base error for invalid order values or lifecycle transitions."""

    code = "ORDER_DOMAIN_ERROR"


class InvalidOrderError(OrderDomainError):
    code = "INVALID_ORDER"


class InvalidOrderTransitionError(OrderDomainError):
    code = "INVALID_ORDER_TRANSITION"


class TemporalOrderError(OrderDomainError):
    code = "ORDER_TEMPORAL_ERROR"


class UnsupportedOrderError(OrderDomainError):
    code = "UNSUPPORTED_ORDER"
