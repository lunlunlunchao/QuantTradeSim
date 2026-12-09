"""Deterministic synthetic A-share data for offline development and testing.

The series contain trends and cycles so that a moving-average strategy
produces meaningful trades without any network access or paid data source.
"""

from __future__ import annotations

import math
import random
from datetime import date

from ...common.models import Bar
from ...common.utils import board_of, clamp, limit_prices, to_date, trading_dates
from .base import DataSource

DEFAULT_SYMBOLS = ["000001.SZ", "600000.SH", "000858.SZ", "600519.SH"]
_BASE_PRICE = {"000001.SZ": 11.0, "600000.SH": 8.5, "000858.SZ": 150.0, "600519.SH": 1700.0}


def _seed_for(symbol: str, base_seed: int) -> int:
    return base_seed + sum(ord(ch) * (i + 1) for i, ch in enumerate(symbol))


class MockSource(DataSource):
    name = "mock"

    def __init__(self, seed: int = 20240101, symbols: list[str] | None = None):
        self.seed = seed
        self.symbols = list(symbols or DEFAULT_SYMBOLS)

    def stock_list(self, on_date: str | date) -> list[str]:
        return list(self.symbols)

    def daily_bars(self, symbol: str, start: str, end: str) -> list[Bar]:
        dates = trading_dates(start, end)
        rng = random.Random(_seed_for(symbol, self.seed))
        price = _BASE_PRICE.get(symbol, 10.0)
        phase = rng.random() * 2 * math.pi
        board = board_of(symbol)
        bars: list[Bar] = []

        for i, day in enumerate(dates):
            drift = 0.0004 + 0.0035 * math.sin(i / 18.0 + phase)
            shock = rng.gauss(0.0, 0.014)
            ret = clamp(drift + shock, -0.09, 0.09)

            down, up = limit_prices(price, board)
            close = clamp(price * (1 + ret), down, up)
            open_ = clamp(price * (1 + rng.gauss(0.0, 0.004)), down, up)
            high = clamp(max(open_, close) * (1 + abs(rng.gauss(0.0, 0.006))), down, up)
            low = clamp(min(open_, close) * (1 - abs(rng.gauss(0.0, 0.006))), down, up)
            volume = int(1_000_000 * (1 + abs(rng.gauss(0.0, 0.5))))

            bars.append(
                Bar(
                    symbol=symbol,
                    dt=to_date(day),
                    open=round(open_, 2),
                    high=round(high, 2),
                    low=round(low, 2),
                    close=round(close, 2),
                    volume=volume,
                    amount=volume * close,
                    adj_factor=1.0,
                    limit_up=up,
                    limit_down=down,
                    suspended=False,
                )
            )
            price = close

        return bars
