"""One CSV file per symbol. Simple, inspectable, zero-dependency storage."""

from __future__ import annotations

import csv
import os
from pathlib import Path

from ...common.models import Bar
from ...common.utils import to_date

FIELDS = [
    "symbol", "dt", "open", "high", "low", "close", "volume", "amount",
    "adj_factor", "limit_up", "limit_down", "suspended",
]


def _safe_name(symbol: str) -> str:
    return symbol.replace("/", "_").replace("\\", "_").replace(":", "_") + ".csv"


def _num(value: str):
    return float(value) if value not in ("", "None") else None


class CsvStore:
    def __init__(self, root: str | os.PathLike[str]):
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)

    def path(self, symbol: str) -> Path:
        return self.root / _safe_name(symbol)

    def has(self, symbol: str) -> bool:
        return self.path(symbol).is_file()

    def list_symbols(self) -> list[str]:
        return sorted(p.stem for p in self.root.glob("*.csv"))

    def save_bars(self, symbol: str, bars: list[Bar]) -> None:
        with self.path(symbol).open("w", newline="", encoding="utf-8") as fh:
            writer = csv.DictWriter(fh, fieldnames=FIELDS)
            writer.writeheader()
            for b in bars:
                writer.writerow(
                    {
                        "symbol": b.symbol,
                        "dt": b.dt.isoformat(),
                        "open": b.open,
                        "high": b.high,
                        "low": b.low,
                        "close": b.close,
                        "volume": b.volume,
                        "amount": b.amount,
                        "adj_factor": b.adj_factor,
                        "limit_up": "" if b.limit_up is None else b.limit_up,
                        "limit_down": "" if b.limit_down is None else b.limit_down,
                        "suspended": int(b.suspended),
                    }
                )

    def load_bars(self, symbol: str) -> list[Bar]:
        path = self.path(symbol)
        if not path.is_file():
            return []
        bars: list[Bar] = []
        with path.open("r", newline="", encoding="utf-8") as fh:
            for row in csv.DictReader(fh):
                bars.append(
                    Bar(
                        symbol=row["symbol"] or symbol,
                        dt=to_date(row["dt"]),
                        open=float(row["open"]),
                        high=float(row["high"]),
                        low=float(row["low"]),
                        close=float(row["close"]),
                        volume=float(row["volume"]),
                        amount=float(row["amount"] or 0),
                        adj_factor=float(row["adj_factor"] or 1),
                        limit_up=_num(row.get("limit_up") or ""),
                        limit_down=_num(row.get("limit_down") or ""),
                        suspended=bool(int(row.get("suspended") or 0)),
                    )
                )
        bars.sort(key=lambda b: b.dt)
        return bars
