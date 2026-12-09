"""Classic dual moving-average crossover strategy."""

from __future__ import annotations

from typing import TYPE_CHECKING

from ..base import Strategy

if TYPE_CHECKING:  # pragma: no cover - typing only
    from ...backtest.context import BacktestContext
    from ...common.models import Bar


class DualMaStrategy(Strategy):
    def __init__(self, fast: int = 5, slow: int = 20, target_percent: float = 0.9):
        super().__init__(fast=fast, slow=slow, target_percent=target_percent)
        self.fast = fast
        self.slow = slow
        self.target_percent = target_percent

    def _ma(self, ctx: "BacktestContext", symbol: str, window: int, offset: int = 0):
        values = ctx.get_history(symbol, "close", window + offset + 1)
        needed = window + offset + 1
        if len(values) < needed:
            return None
        end = len(values) - offset
        return sum(values[end - window:end]) / window

    def on_bar(self, ctx: "BacktestContext", bar: "Bar") -> None:
        symbol = bar.symbol
        fast_now = self._ma(ctx, symbol, self.fast)
        fast_prev = self._ma(ctx, symbol, self.fast, offset=1)
        slow_now = self._ma(ctx, symbol, self.slow)
        slow_prev = self._ma(ctx, symbol, self.slow, offset=1)
        if None in (fast_now, fast_prev, slow_now, slow_prev):
            return

        position = ctx.position(symbol)
        golden = fast_prev <= slow_prev and fast_now > slow_now
        death = fast_prev >= slow_prev and fast_now < slow_now

        if golden and position.quantity == 0:
            ctx.order_target_percent(symbol, self.target_percent, reason="MA golden cross")
        elif death and position.available > 0:
            ctx.order_target_percent(symbol, 0.0, reason="MA death cross")
