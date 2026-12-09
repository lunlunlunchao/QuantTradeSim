"""Eastmoney daily K-line adapter.

The payload can be fetched live with urllib (normal environments) or read from
a cached JSON payload saved by the collector. Prices use fqt=1 (forward-
adjusted), so dividends are reflected in the return series; limit prices are
therefore approximate and are only used to model unfillable orders.
"""

from __future__ import annotations

import json
import urllib.parse
import urllib.request
from pathlib import Path

from ...common.models import Bar
from ...common.utils import limit_prices, to_date
from .base import DataSource

BASE_URL = "https://push2his.eastmoney.com/api/qt/stock/kline/get"


class EastmoneySource(DataSource):
    name = "eastmoney"

    def __init__(self, payload_path: str | Path | None = None, symbols: list[str] | None = None):
        self.payload_path = Path(payload_path) if payload_path else None
        self.symbols = list(symbols or [])

    @staticmethod
    def _secid(symbol: str) -> str:
        code, _, suffix = symbol.partition(".")
        return f"{'1' if suffix.upper() == 'SH' else '0'}.{code}"

    def _url(self, symbol: str, start: str, end: str) -> str:
        query = urllib.parse.urlencode(
            {
                "secid": self._secid(symbol),
                "fields1": "f1,f2,f3,f4,f5,f6",
                "fields2": "f51,f52,f53,f54,f55,f56,f57",
                "klt": "101",
                "fqt": "1",
                "beg": str(start).replace("-", ""),
                "end": str(end).replace("-", ""),
                "lmt": "10000",
            }
        )
        return f"{BASE_URL}?{query}"

    def _fetch(self, symbol: str, start: str, end: str) -> dict:
        req = urllib.request.Request(
            self._url(symbol, start, end),
            headers={"User-Agent": "Mozilla/5.0", "Referer": "https://quote.eastmoney.com/"},
        )
        with urllib.request.urlopen(req, timeout=30) as response:
            return json.loads(response.read().decode("utf-8"))

    def stock_list(self, on_date) -> list[str]:
        return list(self.symbols)

    def daily_bars(self, symbol: str, start: str, end: str) -> list[Bar]:
        if self.payload_path:
            payload = json.loads(self.payload_path.read_text(encoding="utf-8"))
        else:
            payload = self._fetch(symbol, start, end)

        data = payload.get("data")
        if payload.get("rc") != 0 or not data or not data.get("klines"):
            raise ValueError(f"Eastmoney returned no data for {symbol}: {payload.get('rc')}")

        if not self.symbols:
            suffix = "SH" if str(data.get("market")) == "1" else "SZ"
            self.symbols = [f"{data['code']}.{suffix}"]

        first, last = to_date(start), to_date(end)
        bars: list[Bar] = []
        prev_close: float | None = None
        for row in data["klines"]:
            parts = row.split(",")
            day = to_date(parts[0])
            open_, close, high, low = (float(x) for x in parts[1:5])
            volume = float(parts[5])
            amount = float(parts[6])
            down, up = limit_prices(prev_close or close, "MAIN")
            if first <= day <= last:
                bars.append(
                    Bar(
                        symbol=symbol,
                        dt=day,
                        open=open_,
                        high=high,
                        low=low,
                        close=close,
                        volume=volume,
                        amount=amount,
                        adj_factor=1.0,
                        limit_up=up,
                        limit_down=down,
                        suspended=False,
                    )
                )
            prev_close = close
        return bars

    @staticmethod
    def payload_from_webfetch_text(text: str) -> dict:
        """Parse a payload saved from the web_fetch tool's formatted output."""
        return json.loads(text[text.index("{"):])
