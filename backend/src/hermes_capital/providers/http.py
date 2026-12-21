"""Bounded HTTPS transport and resilience primitives for public providers.

The transport is deliberately small and dependency-free.  It accepts only
HTTPS URLs whose hosts are explicitly allowlisted by the provider adapter,
uses bounded response reads, follows only a small number of redirects, and
keeps retry/circuit state injectable for deterministic tests.
"""

from __future__ import annotations

import json
import ssl
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from datetime import UTC, datetime
from email.utils import parsedate_to_datetime
from enum import StrEnum
from http.client import HTTPException, HTTPSConnection
from time import monotonic, sleep
from typing import Any
from urllib.parse import urlencode, urljoin, urlsplit, urlunsplit

from hermes_capital.domain.market_data import MarketDataErrorCode
from hermes_capital.providers.base import ProviderError


@dataclass(frozen=True, slots=True)
class HttpResponse:
    """Small immutable response boundary exposed to provider parsers."""

    status_code: int
    headers: Mapping[str, str]
    body: bytes
    url: str
    received_at: datetime

    def __post_init__(self) -> None:
        if self.received_at.tzinfo is None or self.received_at.utcoffset() is None:
            raise ValueError("HTTP response timestamp must be timezone-aware")
        object.__setattr__(self, "received_at", self.received_at.astimezone(UTC))
        object.__setattr__(
            self,
            "headers",
            {str(key).lower(): str(value) for key, value in self.headers.items()},
        )

    @property
    def text(self) -> str:
        return self.body.decode("utf-8", errors="strict")

    def json(self) -> Any:
        try:
            return json.loads(self.text)
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise HttpTransportError(
                MarketDataErrorCode.INVALID_RESPONSE,
                "La réponse HTTP n'est pas un JSON UTF-8 valide.",
                details={"url": _safe_url(self.url)},
            ) from exc


class HttpTransportError(ProviderError):
    """Expected transport failure with retry classification."""

    def __init__(
        self,
        code: MarketDataErrorCode,
        message: str,
        *,
        retryable: bool = False,
        details: dict[str, str] | None = None,
    ) -> None:
        super().__init__(code, message, details=details)
        self.retryable = retryable


class RateLimiter:
    """Monotonic client-side limiter shared by one provider transport."""

    def __init__(
        self,
        min_interval_seconds: float = 0.05,
        *,
        clock: Callable[[], float] = monotonic,
        sleep_fn: Callable[[float], None] = sleep,
    ) -> None:
        if min_interval_seconds < 0:
            raise ValueError("min_interval_seconds cannot be negative")
        self.min_interval_seconds = min_interval_seconds
        self._clock = clock
        self._sleep = sleep_fn
        self._next_allowed_at: float | None = None

    def wait(self) -> None:
        now = self._clock()
        target = now if self._next_allowed_at is None else max(now, self._next_allowed_at)
        delay = target - now
        if delay > 0:
            self._sleep(delay)
        self._next_allowed_at = target + self.min_interval_seconds


class CircuitState(StrEnum):
    """Operational circuit states exposed for diagnostics and tests."""

    CLOSED = "CLOSED"
    OPEN = "OPEN"
    HALF_OPEN = "HALF_OPEN"


@dataclass(slots=True)
class CircuitBreaker:
    """A small injectable circuit breaker; no real-time sleeps are required in tests."""

    failure_threshold: int = 3
    recovery_seconds: float = 30.0
    clock: Callable[[], float] = monotonic
    _state: CircuitState = field(default=CircuitState.CLOSED, init=False)
    _failures: int = field(default=0, init=False)
    _opened_at: float | None = field(default=None, init=False)
    _half_open_in_flight: bool = field(default=False, init=False)

    @property
    def state(self) -> CircuitState:
        return self._state

    @property
    def failures(self) -> int:
        return self._failures

    def before_call(self) -> None:
        if self._state is CircuitState.OPEN:
            opened_at = self._opened_at
            if opened_at is None or self.clock() - opened_at < self.recovery_seconds:
                raise HttpTransportError(
                    MarketDataErrorCode.PROVIDER_UNAVAILABLE,
                    "Le circuit du fournisseur est ouvert après des échecs répétés.",
                    retryable=False,
                    details={"circuit_state": self._state.value},
                )
            self._state = CircuitState.HALF_OPEN
            self._half_open_in_flight = False
        if self._state is CircuitState.HALF_OPEN:
            if self._half_open_in_flight:
                raise HttpTransportError(
                    MarketDataErrorCode.PROVIDER_UNAVAILABLE,
                    "Le circuit est en phase HALF_OPEN et attend le résultat de la sonde.",
                    retryable=False,
                    details={"circuit_state": self._state.value},
                )
            self._half_open_in_flight = True

    def record_success(self) -> None:
        self._state = CircuitState.CLOSED
        self._failures = 0
        self._opened_at = None
        self._half_open_in_flight = False

    def record_failure(self) -> None:
        self._half_open_in_flight = False
        self._failures += 1
        if self._state is CircuitState.HALF_OPEN or self._failures >= self.failure_threshold:
            self._state = CircuitState.OPEN
            self._opened_at = self.clock()


@dataclass(frozen=True, slots=True)
class HttpTransportSettings:
    """Explicit safety limits for one public provider transport."""

    allowed_hosts: frozenset[str]
    connect_timeout_seconds: float = 5.0
    read_timeout_seconds: float = 10.0
    max_response_bytes: int = 1_000_000
    max_redirects: int = 2
    max_attempts: int = 3
    backoff_base_seconds: float = 0.25
    jitter_seconds: float = 0.10
    min_request_interval_seconds: float = 0.05
    deduplication_seconds: float = 1.0
    circuit_failure_threshold: int = 3
    circuit_recovery_seconds: float = 30.0

    def __post_init__(self) -> None:
        if not self.allowed_hosts:
            raise ValueError("At least one HTTPS host must be allowlisted")
        for name in (
            "connect_timeout_seconds",
            "read_timeout_seconds",
            "backoff_base_seconds",
            "jitter_seconds",
            "min_request_interval_seconds",
            "deduplication_seconds",
            "circuit_recovery_seconds",
        ):
            if getattr(self, name) < 0:
                raise ValueError(f"{name} cannot be negative")
        if self.max_response_bytes < 1:
            raise ValueError("max_response_bytes must be positive")
        if self.max_redirects < 0 or self.max_attempts < 1 or self.circuit_failure_threshold < 1:
            raise ValueError("Transport bounds are invalid")


class HttpsTransport:
    """Allowlisted HTTPS GET transport with retry, deduplication and circuit state."""

    def __init__(
        self,
        settings: HttpTransportSettings,
        *,
        sleep_fn: Callable[[float], None] = sleep,
        random_fn: Callable[[], float] | None = None,
        clock: Callable[[], float] = monotonic,
        now: Callable[[], datetime] | None = None,
    ) -> None:
        self.settings = settings
        self._sleep = sleep_fn
        self._random = random_fn or _random_fraction
        self._clock = clock
        self._now = now or (lambda: datetime.now(UTC))
        self.rate_limiter = RateLimiter(
            settings.min_request_interval_seconds,
            clock=clock,
            sleep_fn=sleep_fn,
        )
        self._last_success_at: datetime | None = None
        self.circuit = CircuitBreaker(
            failure_threshold=settings.circuit_failure_threshold,
            recovery_seconds=settings.circuit_recovery_seconds,
            clock=clock,
        )
        self._recent: dict[str, tuple[float, HttpResponse]] = {}

    @property
    def last_success_at(self) -> datetime | None:
        return self._last_success_at

    def get(
        self,
        url: str,
        *,
        params: Mapping[str, str | int | float] | None = None,
        headers: Mapping[str, str] | None = None,
    ) -> HttpResponse:
        target = _validated_url(url, self.settings.allowed_hosts, params=params)
        dedup_key = target
        recent = self._recent.get(dedup_key)
        if recent is not None and self._clock() - recent[0] <= self.settings.deduplication_seconds:
            return recent[1]

        self.circuit.before_call()
        last_error: HttpTransportError | None = None
        for attempt in range(1, self.settings.max_attempts + 1):
            self.rate_limiter.wait()
            try:
                response = self._request_with_redirects(target, headers=headers or {})
            except HttpTransportError as error:
                last_error = error
                if not error.retryable or attempt >= self.settings.max_attempts:
                    self.circuit.record_failure()
                    raise
                self._backoff(attempt, None)
                continue
            if response.status_code in {429, 500, 502, 503, 504}:
                retryable = response.status_code in {429, 500, 502, 503, 504}
                retry_after = _retry_after_seconds(response.headers)
                last_error = HttpTransportError(
                    _status_code(response.status_code),
                    f"Le fournisseur a renvoyé HTTP {response.status_code}.",
                    retryable=retryable,
                    details={
                        "http_status": str(response.status_code),
                        "url": _safe_url(response.url),
                    },
                )
                if attempt < self.settings.max_attempts:
                    self._backoff(attempt, retry_after)
                    continue
                self.circuit.record_failure()
                raise last_error
            self.circuit.record_success()
            self._last_success_at = response.received_at
            self._recent[dedup_key] = (self._clock(), response)
            return response
        self.circuit.record_failure()
        if last_error is not None:
            raise last_error
        raise HttpTransportError(
            MarketDataErrorCode.PROVIDER_UNAVAILABLE,
            "Le transport a échoué sans résultat.",
            retryable=False,
        )

    def _backoff(self, attempt: int, retry_after: float | None) -> None:
        if retry_after is not None:
            delay = retry_after
        else:
            delay = self.settings.backoff_base_seconds * (2 ** (attempt - 1))
            delay += self.settings.jitter_seconds * self._random()
        self._sleep(delay)

    def _request_with_redirects(self, url: str, *, headers: Mapping[str, str]) -> HttpResponse:
        current = url
        for redirect_count in range(self.settings.max_redirects + 1):
            response = self._request_once(current, headers=headers)
            if response.status_code not in {301, 302, 303, 307, 308}:
                return response
            location = response.headers.get("location")
            if not location:
                raise HttpTransportError(
                    MarketDataErrorCode.INVALID_RESPONSE,
                    "La redirection HTTPS ne contient pas de destination.",
                    details={"url": _safe_url(current)},
                )
            if redirect_count >= self.settings.max_redirects:
                raise HttpTransportError(
                    MarketDataErrorCode.PROVIDER_UNAVAILABLE,
                    "Le nombre maximal de redirections a été atteint.",
                    details={"url": _safe_url(current)},
                )
            current = _validated_url(
                urljoin(current, location), self.settings.allowed_hosts, params=None
            )
        raise HttpTransportError(
            MarketDataErrorCode.PROVIDER_UNAVAILABLE,
            "La chaîne de redirection HTTPS est invalide.",
        )

    def _request_once(self, url: str, *, headers: Mapping[str, str]) -> HttpResponse:
        parsed = urlsplit(url)
        host = parsed.hostname
        if host is None:
            raise HttpTransportError(
                MarketDataErrorCode.INVALID_RESPONSE,
                "L'URL HTTPS ne contient pas d'hôte.",
            )
        path = parsed.path or "/"
        if parsed.query:
            path = f"{path}?{parsed.query}"
        connection: HTTPSConnection | None = None
        try:
            context = ssl.create_default_context()
            connection = HTTPSConnection(
                host,
                port=parsed.port or 443,
                timeout=self.settings.connect_timeout_seconds,
                context=context,
            )
            request_headers = {
                "Accept": "application/json, text/csv;q=0.9, */*;q=0.1",
                "Accept-Encoding": "identity",
                "User-Agent": "HermesCapital-M07.1/0.7.1-dev",
            }
            request_headers.update(headers)
            connection.request("GET", path, headers=request_headers)
            response = connection.getresponse()
            if connection.sock is not None:
                connection.sock.settimeout(self.settings.read_timeout_seconds)
            content_length = response.getheader("Content-Length")
            if (
                content_length is not None
                and int(content_length) > self.settings.max_response_bytes
            ):
                raise HttpTransportError(
                    MarketDataErrorCode.INVALID_RESPONSE,
                    "La réponse du fournisseur dépasse la limite configurée.",
                    details={"max_response_bytes": str(self.settings.max_response_bytes)},
                )
            body = response.read(self.settings.max_response_bytes + 1)
            if len(body) > self.settings.max_response_bytes:
                raise HttpTransportError(
                    MarketDataErrorCode.INVALID_RESPONSE,
                    "La réponse du fournisseur dépasse la limite configurée.",
                    details={"max_response_bytes": str(self.settings.max_response_bytes)},
                )
            return HttpResponse(
                response.status,
                {str(key): str(value) for key, value in response.getheaders()},
                body,
                url,
                self._now(),
            )
        except HttpTransportError:
            raise
        except TimeoutError as exc:
            raise HttpTransportError(
                MarketDataErrorCode.NETWORK_TIMEOUT,
                "Le transport HTTPS a dépassé son délai.",
                retryable=True,
                details={"url": _safe_url(url)},
            ) from exc
        except (OSError, HTTPException, ssl.SSLError) as exc:
            raise HttpTransportError(
                MarketDataErrorCode.PROVIDER_UNAVAILABLE,
                "Le transport HTTPS n'est pas disponible.",
                retryable=True,
                details={"url": _safe_url(url), "error_type": type(exc).__name__},
            ) from exc
        finally:
            if connection is not None:
                connection.close()


def _validated_url(
    url: str,
    allowed_hosts: frozenset[str],
    *,
    params: Mapping[str, str | int | float] | None,
) -> str:
    parsed = urlsplit(url)
    host = (parsed.hostname or "").lower()
    if parsed.scheme.lower() != "https" or host not in allowed_hosts:
        raise HttpTransportError(
            MarketDataErrorCode.ACCESS_DENIED,
            "La destination HTTPS n'est pas allowlistée.",
            details={"host": host or "<missing>"},
        )
    if parsed.username is not None or parsed.password is not None:
        raise HttpTransportError(
            MarketDataErrorCode.ACCESS_DENIED,
            "Les identifiants dans l'URL sont interdits.",
        )
    if parsed.port not in {None, 443}:
        raise HttpTransportError(
            MarketDataErrorCode.ACCESS_DENIED,
            "Seul le port HTTPS 443 est autorisé.",
        )
    query = parsed.query
    if params:
        query = urlencode(
            tuple(
                list(_existing_query(query))
                + [(str(key), str(value)) for key, value in params.items()]
            )
        )
    return urlunsplit(("https", host, parsed.path or "/", query, ""))


def _existing_query(query: str) -> tuple[tuple[str, str], ...]:
    if not query:
        return ()
    from urllib.parse import parse_qsl

    return tuple(parse_qsl(query, keep_blank_values=True))


def _retry_after_seconds(headers: Mapping[str, str]) -> float | None:
    value = headers.get("retry-after")
    if value is None:
        return None
    try:
        return max(0.0, float(value))
    except ValueError:
        try:
            target = parsedate_to_datetime(value)
            if target.tzinfo is None:
                target = target.replace(tzinfo=UTC)
            return max(0.0, (target.astimezone(UTC) - datetime.now(UTC)).total_seconds())
        except (TypeError, ValueError, OverflowError):
            return None


def _status_code(status: int) -> MarketDataErrorCode:
    if status == 429:
        return MarketDataErrorCode.RATE_LIMITED
    if status in {408, 504}:
        return MarketDataErrorCode.NETWORK_TIMEOUT
    return MarketDataErrorCode.PROVIDER_UNAVAILABLE


def _safe_url(url: str) -> str:
    parsed = urlsplit(url)
    return urlunsplit((parsed.scheme, parsed.netloc, parsed.path, "", ""))


def _random_fraction() -> float:
    import random

    return random.random()
