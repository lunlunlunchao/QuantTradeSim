"""Event-driven backtest loop.

Daily order of events:
  1. T+1 release (yesterday's buys become sellable)
  2. Execute yesterday's signals at today's open (with A-share constraints)
  3. Deliver today's bars to the strategy; new orders wait for the next open
  4. Mark positions to market and record equity
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from ..common.config import BacktestConfig
from ..common.models import Bar, DailyRecord, Fill
from ..common.utils import to_date
from ..strategy.base import Strategy
from .context import BacktestContext
from .matcher import Matcher
from .metrics import Metrics, compute_metrics
from .portfolio import Account


@dataclass
class BacktestResult:
    config: BacktestConfig
    strategy: str
    params: dict[str, Any]
    equity_curve: list[DailyRecord]
    fills: list[Fill]
    orders: list[Any]
    signals: list[Any]
    logs: list[str]
    metrics: Metrics


class Engine:
    def __init__(self, config: BacktestConfig, market: dict[str, list[Bar]], strategy: Strategy):
        self.config = config
        self.market = {s: sorted(bars, key=lambda b: b.dt) for s, bars in market.items()}
        self.strategy = strategy
        self.matcher = Matcher(config)

    def run(self) -> BacktestResult:
        first, last = to_date(self.config.start), to_date(self.config.end)
        bar_maps = {symbol: {b.dt: b for b in bars} for symbol, bars in self.market.items()}
        dates = sorted(
            {b.dt for symbol, bars in self.market.items() for b in bars if first <= b.dt <= last}
        )
        if not dates:
            raise ValueError(f"no bars between {self.config.start} and {self.config.end}")

        account = Account(self.config.initial_cash)
        ctx = BacktestContext(self.config, account, self.market)
        self.strategy.init(ctx)
        fills: list[Fill] = []
        records: list[DailyRecord] = []

        for day in dates:
            ctx.set_date(day)
            account.release_t1()
            self.strategy.before_trading(ctx, day)

            # Yesterday's orders execute at today's open.
            for order in list(ctx.pending_orders):
                bar = self._bar_on(order.symbol, day, bar_maps)
                fill, reason = self.matcher.match(order, bar, account)
                if fill:
                    order.status = "FILLED"
                    fills.append(fill)
                    ctx.on_fill(fill)
                else:
                    order.status = "REJECTED"
                    order.reason = reason
                    ctx.log(f"REJECT {order.side} {order.symbol}: {reason}")
            ctx.clear_pending()

            # Strategy sees today's bar; any new order waits for the next open.
            for symbol in sorted(bar_maps):
                bar = bar_maps[symbol].get(day)
                if bar is None or bar.suspended:
                    continue
                ctx.advance(symbol, bar)
                self.strategy.on_bar(ctx, bar)

            prices = {s: bar_maps[s][day].close for s in bar_maps if day in bar_maps[s]}
            account.update_prices(prices)
            held = sum(1 for p in account.positions.values() if p.quantity > 0)
            records.append(DailyRecord(day, account.cash, account.equity(), held))

        metrics = compute_metrics(records, fills, self.config.initial_cash)
        return BacktestResult(
            config=self.config,
            strategy=self.strategy.name,
            params=self.strategy.params,
            equity_curve=records,
            fills=fills,
            orders=ctx.all_orders,
            signals=ctx.signals,
            logs=ctx.logs,
            metrics=metrics,
        )

    @staticmethod
    def _bar_on(symbol: str, day, bar_maps: dict[str, dict]) -> Bar | None:
        return bar_maps.get(symbol, {}).get(day)
