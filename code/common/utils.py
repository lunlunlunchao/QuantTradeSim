"""Small, dependency-free helpers."""

from __future__ import annotations

import math
from datetime import date, timedelta
from typing import Iterable


def to_date(value: str | date) -> date:
    return value if isinstance(value, date) else date.fromisoformat(str(value)[:10])


def trading_dates(start: str | date, end: str | date) -> list[date]:
    """Weekday calendar used by the mock source. Real sources use their own calendar."""
    cur, last = to_date(start), to_date(end)
    out: list[date] = []
    while cur <= last:
        if cur.weekday() < 5:
            out.append(cur)
        cur += timedelta(days=1)
    return out


def round_lot(quantity: int, lot_size: int = 100) -> int:
    """Round down to a whole lot (A-share buy units)."""
    if lot_size <= 0 or quantity <= 0:
        return 0
    return int(quantity // lot_size) * lot_size


def limit_prices(prev_close: float, board: str = "MAIN") -> tuple[float, float]:
    """Return (limit_down, limit_up) rounded to 2 decimals.

    board: MAIN(10%), STAR/GEM(20%), BJ(30%), ST(5%).
    New listings without a price limit are not modelled in this version.
    """
    ratios = {"MAIN": 0.10, "STAR": 0.20, "GEM": 0.20, "BJ": 0.30, "ST": 0.05}
    ratio = ratios.get(board.upper(), 0.10)
    up = math.floor((prev_close * (1 + ratio)) * 100 + 0.5) / 100
    down = math.ceil((prev_close * (1 - ratio)) * 100 - 0.5) / 100
    return down, up


def board_of(symbol: str) -> str:
    code = symbol.split(".")[0]
    if code.startswith(("688", "689")):
        return "STAR"
    if code.startswith(("300", "301")):
        return "GEM"
    if code.startswith(("8", "4", "92")):
        return "BJ"
    return "MAIN"


def is_etf(symbol: str) -> bool:
    """True for exchange-traded funds (A-share ETF codes)."""
    code = symbol.split(".")[0]
    return code.startswith(("51", "52", "56", "58", "15", "16"))


def clamp(value: float, low: float, high: float) -> float:
    return max(low, min(value, high))


def max_drawdown(equity: Iterable[float]) -> tuple[float, int, int]:
    """Return (max drawdown as positive fraction, peak index, trough index)."""
    values = list(equity)
    if not values:
        return 0.0, -1, -1
    peak = values[0]
    peak_i = 0
    worst, worst_peak, worst_trough = 0.0, 0, 0
    for i, v in enumerate(values):
        if v > peak:
            peak, peak_i = v, i
        dd = (peak - v) / peak if peak > 0 else 0.0
        if dd > worst:
            worst, worst_peak, worst_trough = dd, peak_i, i
    return worst, worst_peak, worst_trough
