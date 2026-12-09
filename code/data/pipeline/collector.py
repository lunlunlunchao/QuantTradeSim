"""Collect daily bars into a cache directory and load them for backtests."""

from __future__ import annotations

import os
from pathlib import Path

from ...common.models import Bar
from ...common.utils import to_date
from ..sources.base import DataSource
from ..storage.csv_store import CsvStore


def validate_bars(bars: list[Bar]) -> list[str]:
    """Return a list of data-quality issues (empty means clean)."""
    issues: list[str] = []
    for b in bars:
        if min(b.open, b.high, b.low, b.close) <= 0:
            issues.append(f"{b.symbol} {b.dt}: non-positive price")
        if b.high < max(b.open, b.close) or b.low > min(b.open, b.close):
            issues.append(f"{b.symbol} {b.dt}: inconsistent OHLC")
        if b.volume < 0:
            issues.append(f"{b.symbol} {b.dt}: negative volume")
    return issues


def collect_daily(
    source: DataSource,
    symbols: list[str],
    start: str,
    end: str,
    out_dir: str | os.PathLike[str],
    refresh: bool = False,
) -> dict[str, list[Bar]]:
    """Fetch and cache bars. Existing cache is reused unless `refresh` is true."""
    store = CsvStore(out_dir)
    result: dict[str, list[Bar]] = {}
    for symbol in symbols:
        if not refresh and store.has(symbol):
            result[symbol] = store.load_bars(symbol)
            continue
        bars = source.daily_bars(symbol, start, end)
        issues = validate_bars(bars)
        if issues:
            raise ValueError("; ".join(issues[:5]))
        if bars:
            store.save_bars(symbol, bars)
            result[symbol] = bars
    return result


def load_market(
    data_dir: str | os.PathLike[str],
    start: str | None = None,
    end: str | None = None,
    symbols: list[str] | None = None,
) -> dict[str, list[Bar]]:
    store = CsvStore(Path(data_dir))
    chosen = symbols or store.list_symbols()
    first, last = (to_date(start) if start else None), (to_date(end) if end else None)
    market: dict[str, list[Bar]] = {}
    for symbol in chosen:
        bars = store.load_bars(symbol)
        if first:
            bars = [b for b in bars if b.dt >= first]
        if last:
            bars = [b for b in bars if b.dt <= last]
        if bars:
            market[symbol] = bars
    return market
