"""Regression checks for A-share rules and look-ahead protection.

Run directly: python -m code.tests.test_core
"""

from __future__ import annotations

from dataclasses import replace
from datetime import date

from ..backtest.costs import calc_fee
from ..backtest.engine import Engine
from ..backtest.matcher import Matcher
from ..backtest.portfolio import Account
from ..common.config import BacktestConfig
from ..common.models import Bar, Order
from ..strategy.base import Strategy


def _bars(symbol: str, days: int, price: float = 10.0) -> list[Bar]:
    out = []
    for i in range(days):
        day = date(2023, 1, 2 + i)
        out.append(
            Bar(
                symbol=symbol,
                dt=day,
                open=price,
                high=price,
                low=price,
                close=price,
                volume=1000,
                limit_up=price * 1.1,
                limit_down=price * 0.9,
            )
        )
    return out


class BuyThenSellSameBar(Strategy):
    def on_bar(self, ctx, bar):
        if self._done:
            return
        self._done = True
        ctx.order_shares(bar.symbol, 100, reason="test buy")
        ctx.order_shares(bar.symbol, -100, reason="test sell")

    def init(self, ctx):
        self._done = False


class HistoryProbe(Strategy):
    def __init__(self):
        super().__init__()
        self.lengths = []

    def on_bar(self, ctx, bar):
        self.lengths.append(len(ctx.get_history(bar.symbol, "close", 20)))


def test_t1_blocks_same_day_sell():
    symbol = "000001.SZ"
    strategy = BuyThenSellSameBar()
    cfg = BacktestConfig(start="2023-01-02", end="2023-01-06")
    result = Engine(cfg, {symbol: _bars(symbol, 5)}, strategy).run()
    buy = [o for o in result.orders if o.side == "BUY"]
    sell = [o for o in result.orders if o.side == "SELL"]
    assert len(buy) == 1 and len(sell) == 1
    assert buy[0].status == "FILLED"
    assert sell[0].status == "REJECTED"
    assert "T+1" in sell[0].reason


def test_limit_up_rejects_buy():
    cfg = BacktestConfig(start="2023-01-02", end="2023-01-02")
    base = _bars("000001.SZ", 1)[0]
    bar = replace(base, open=base.limit_up, high=base.limit_up, close=base.limit_up)
    order = Order("T1", bar.symbol, bar.dt, "BUY", 100)
    fill, reason = Matcher(cfg).match(order, bar, Account(cfg.initial_cash))
    assert fill is None and "limit up" in reason


def test_history_never_sees_future():
    symbol = "000001.SZ"
    strategy = HistoryProbe()
    cfg = BacktestConfig(start="2023-01-02", end="2023-01-06")
    Engine(cfg, {symbol: _bars(symbol, 5)}, strategy).run()
    assert strategy.lengths == [1, 2, 3, 4, 5]


def test_sell_stamp_duty_is_charged():
    cfg = BacktestConfig(start="2023-01-02", end="2023-01-02")
    buy_fee = calc_fee("BUY", 10_000, cfg)
    sell_fee = calc_fee("SELL", 10_000, cfg)
    assert sell_fee > buy_fee
    assert abs((sell_fee - buy_fee) - 10_000 * cfg.stamp_duty_rate) < 1e-6


def main() -> int:
    checks = [
        test_t1_blocks_same_day_sell,
        test_limit_up_rejects_buy,
        test_history_never_sees_future,
        test_sell_stamp_duty_is_charged,
    ]
    for check in checks:
        check()
        print(f"PASS {check.__name__}")
    print(f"All {len(checks)} checks passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
