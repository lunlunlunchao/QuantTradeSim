"""Baseline benchmark: invest nearly all cash once, then hold.

This is the reference strategy for the 均线回归测试 project. It intentionally
has no timing logic: any mean-reversion strategy must beat this buy-and-hold
benchmark on a risk-adjusted basis to be worth considering.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from ..base import Strategy

if TYPE_CHECKING:  # pragma: no cover - typing only
    from ...backtest.context import BacktestContext
    from ...common.models import Bar


class BaselineBuyHoldStrategy(Strategy):
    def __init__(self, target_percent: float = 0.999):
        super().__init__(target_percent=target_percent)
        self.target_percent = target_percent
        self._entered = False

    def init(self, ctx: "BacktestContext") -> None:
        self._entered = False

    def on_bar(self, ctx: "BacktestContext", bar: "Bar") -> None:
        if self._entered:
            return
        self._entered = True
        ctx.order_target_percent(bar.symbol, self.target_percent, reason="baseline full allocation")
