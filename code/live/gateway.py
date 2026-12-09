"""Market data gateway abstraction for paper/live mode."""

from __future__ import annotations

from abc import ABC, abstractmethod
from datetime import date

from ..common.models import Bar


class MarketGateway(ABC):
    @abstractmethod
    def subscribe(self, symbols: list[str]) -> None:
        ...

    @abstractmethod
    def next_bar(self) -> Bar | None:
        """Return the next bar in chronological order, or None when stopped."""
        ...

    def on_day_start(self, dt: date) -> None:
        """Hook for daily housekeeping (T+1 release, risk refresh)."""


class ReplayGateway(MarketGateway):
    """Replay cached daily bars for deterministic simulation."""

    def __init__(self, market: dict[str, list[Bar]]):
        self._events = sorted(
            (bar for bars in market.values() for bar in bars), key=lambda b: (b.dt, b.symbol)
        )
        self._cursor = 0

    def subscribe(self, symbols: list[str]) -> None:
        self._events = [b for b in self._events if b.symbol in set(symbols)]

    def next_bar(self) -> Bar | None:
        if self._cursor >= len(self._events):
            return None
        bar = self._events[self._cursor]
        self._cursor += 1
        return bar
