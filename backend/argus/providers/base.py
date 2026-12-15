"""Provider-neutral market data types.

Each adapter implements only what its source supports; `MarketService` chooses
the order of adapters per data type and falls back when one fails.
"""

from __future__ import annotations

import math
import re
from dataclasses import asdict, dataclass, replace
from datetime import datetime
from typing import Protocol, runtime_checkable
from urllib.parse import urlsplit

import httpx


class ProviderError(Exception):
    """A provider could not serve the request (network, rate limit, unknown symbol...)."""


_HTTPX_STATUS = re.compile(r"(?:Client|Server|Redirect|Informational) error '(\d{3})[^']*' for url '([^']*)'")
_URL = re.compile(r"https?://[^\s'\"<>)]+")
REASON_MAX = 200


def _host(url) -> str:
    return urlsplit(str(url)).hostname or "the server"


def _short_text(text: str) -> str:
    """httpx's paragraph ("Client error '403 Forbidden' for url '…' For more information check: …") as
    "HTTP 403 from host"; any other URL as its host; one line, capped."""
    text = _HTTPX_STATUS.sub(lambda m: f"HTTP {m.group(1)} from {_host(m.group(2))}", text)
    text = re.sub(r"\s*For more information check:.*", "", text, flags=re.S)
    text = _URL.sub(lambda m: _host(m.group(0)), text)
    text = " ".join(text.split())
    return text if len(text) <= REASON_MAX else text[:REASON_MAX - 1].rstrip() + "…"


def short_reason(e: BaseException) -> str:
    """A failed source's reason in a few plain words for a banner ("HTTP 404 from home.treasury.gov",
    "timed out"), never httpx's paragraph, a URL or an internal cache key (B-158). A wrapper that only
    prefixes its cause ("quotes:27:-398…:fields: …", "yahoo quote batch: …") keeps a prefix that reads as
    words and drops one that's a key (no spaces)."""
    if isinstance(e, httpx.HTTPStatusError):
        return f"HTTP {e.response.status_code} from {_host(e.request.url)}"
    if isinstance(e, httpx.TimeoutException):
        return "timed out"
    if isinstance(e, httpx.TransportError):
        try:
            return f"couldn't reach {_host(e.request.url)}"
        except RuntimeError:  # no request attached
            return "couldn't connect"
    if isinstance(e, KeyError):
        return f"unexpected answer (no {e})"
    text, cause = str(e), e.__cause__
    if cause is not None and str(cause) and text.endswith(str(cause)):
        prefix = text[:len(text) - len(str(cause))].rstrip(": ")
        inner = short_reason(cause)
        return f"{prefix}: {inner}" if prefix and " " in prefix else inner
    return _short_text(text) or type(e).__name__


@dataclass
class Quote:
    symbol: str
    price: float
    prev_close: float | None
    open: float | None
    high: float | None
    low: float | None
    as_of: datetime
    source: str
    delayed: bool = False
    # Pre-market or after-hours trading since the last regular close; `price` stays the regular one.
    ext_price: float | None = None
    ext_as_of: datetime | None = None
    ext_session: str | None = None  # "pre" | "post"
    # Cash per share going ex in this quote's session (B-248). `prev_close` is then the unadjusted close,
    # so `change` is the price move; the dividend is income beside it, not part of it.
    ex_dividend: float | None = None

    @property
    def change(self) -> float | None:
        return None if self.prev_close is None else self.price - self.prev_close

    @property
    def change_pct(self) -> float | None:
        if not self.prev_close:
            return None
        return (self.price / self.prev_close - 1) * 100

    @property
    def ext_change(self) -> float | None:
        """Extended-hours move from the regular price (the last close)."""
        return None if self.ext_price is None else self.ext_price - self.price

    @property
    def ext_change_pct(self) -> float | None:
        return None if self.ext_price is None or not self.price else (self.ext_price / self.price - 1) * 100

    def without_ext(self) -> Quote:
        return replace(self, ext_price=None, ext_as_of=None, ext_session=None)

    def to_dict(self) -> dict:
        from argus.market_calendar import session_date  # base types stay import-light

        d = asdict(self)
        d["as_of"] = self.as_of.isoformat()
        d["ext_as_of"] = self.ext_as_of.isoformat() if self.ext_as_of else None
        d["ext_change"] = self.ext_change
        d["ext_change_pct"] = self.ext_change_pct
        # Trading day the price belongs to; fetch-time stamps (Yahoo) on a weekend map to Friday.
        d["session_date"] = session_date(self.as_of).isoformat()
        d["change"] = self.change
        d["change_pct"] = self.change_pct
        return d


@dataclass
class Bar:
    ts: datetime
    o: float
    h: float
    l: float  # noqa: E741
    c: float
    v: float
    split: float = 0.0  # Yahoo's split ratio effective this session (new shares per old); 0 for none

    @property
    def complete(self) -> bool:
        """Yahoo sometimes serves the latest session with a NaN close (SPY 2026-11-02); such a bar
        must not be stored, or it fails the whole batch insert."""
        return all(isinstance(x, (int, float)) and math.isfinite(x) for x in (self.o, self.h, self.l, self.c))


@dataclass
class SymbolInfo:
    symbol: str
    name: str | None
    type: str | None
    exchange: str | None = None


@runtime_checkable
class QuoteProvider(Protocol):
    name: str

    def get_quotes(self, symbols: list[str]) -> dict[str, Quote]:
        """Return quotes for the symbols it could resolve; missing keys mean unknown or failed."""
        ...


@runtime_checkable
class HistoryProvider(Protocol):
    name: str

    def get_history(self, symbol: str, start: datetime, end: datetime | None, interval: str) -> list[Bar]: ...


@runtime_checkable
class FundamentalsProvider(Protocol):
    name: str

    def get_metrics(self, symbol: str) -> dict[str, float | None]:
        """Normalized metric names (see `argus.services.market.METRIC_FIELDS`)."""
        ...
