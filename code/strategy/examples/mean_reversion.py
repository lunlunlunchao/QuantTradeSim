"""Mean reversion strategy for the 均线回归测试 project.

Entry: price falls more than `entry_z` standard deviations below its MA.
Exit: price returns to the moving average, or the holding period expires.
All signals use only history up to the current bar; fills occur next open.
"""

from __future__ import annotations

import math
from typing import TYPE_CHECKING

from ..base import Strategy

if TYPE_CHECKING:  # pragma: no cover - typing only
    from ...backtest.context import BacktestContext
    from ...common.models import Bar


class MeanReversionStrategy(Strategy):
    def __init__(
        self,
        window: int = 20,
        entry_z: float = -1.5,
        exit_z: float = 0.0,
        target_percent: float = 0.99,
        max_hold_bars: int = 20,
        cooldown_bars: int = 5,
    ):
        super().__init__(
            window=window,
            entry_z=entry_z,
            exit_z=exit_z,
            target_percent=target_percent,
            max_hold_bars=max_hold_bars,
            cooldown_bars=cooldown_bars,
        )
        self.window = window
        self.entry_z = entry_z
        self.exit_z = exit_z
        self.target_percent = target_percent
        self.max_hold_bars = max_hold_bars
        self.cooldown_bars = cooldown_bars
        self._hold_bars = 0
        self._cooldown = 0

    def init(self, ctx: "BacktestContext") -> None:
        self._hold_bars = 0
        self._cooldown = 0

    def on_bar(self, ctx: "BacktestContext", bar: "Bar") -> None:
        if self._cooldown > 0:
            self._cooldown -= 1

        closes = ctx.get_history(bar.symbol, "close", self.window)
        if len(closes) < self.window:
            return
        mean = sum(closes) / self.window
        variance = sum((x - mean) ** 2 for x in closes) / self.window
        std = math.sqrt(variance)
        if std <= 0:
            return
        z = (bar.close - mean) / std
        position = ctx.position(bar.symbol)

        if position.quantity == 0:
            if z <= self.entry_z and self._cooldown == 0:
                ctx.order_target_percent(
                    bar.symbol, self.target_percent, reason=f"mean reversion entry z={z:.2f}"
                )
                self._hold_bars = 0
        else:
            self._hold_bars += 1
            if z >= self.exit_z or self._hold_bars >= self.max_hold_bars:
                reason = (
                    f"revert to MA z={z:.2f}"
                    if z >= self.exit_z
                    else f"max hold {self.max_hold_bars} bars"
                )
                ctx.order_target_percent(bar.symbol, 0.0, reason=reason)
                self._cooldown = self.cooldown_bars
