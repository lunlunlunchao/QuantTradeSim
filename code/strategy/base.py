"""Base class for user strategies.

Lifecycle: init(ctx) -> for each day: before_trading(ctx, dt) -> on_bar(ctx, bar).
Orders created in on_bar are executed on the NEXT bar's open, which prevents
same-bar look-ahead.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from datetime import date
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:  # pragma: no cover - typing only
    from ..backtest.context import BacktestContext


class Strategy(ABC):
    def __init__(self, **params: Any):
        self.params = params
        self.name = self.__class__.__name__

    def init(self, ctx: "BacktestContext") -> None:
        """Called once before the first bar."""

    def before_trading(self, ctx: "BacktestContext", dt: date) -> None:
        """Called at the start of each trading day."""

    @abstractmethod
    def on_bar(self, ctx: "BacktestContext", bar) -> None:
        """Called for each symbol's bar. Only history up to this bar is visible."""
        raise NotImplementedError
