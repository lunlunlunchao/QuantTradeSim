"""AkShare adapter for real A-share daily data (optional dependency).

Note: prices are fetched with hfq adjustment. Limit prices are therefore
approximate for historical dates; a production source should store raw prices
plus an adjustment factor and derive limits from raw pre-close.
"""

from __future__ import annotations

from datetime import date

from ...common.models import Bar
from ...common.utils import board_of, limit_prices, to_date
from .base import DataSource


class AkShareSource(DataSource):
    name = "akshare"

    def __init__(self):
        try:
            import akshare as ak  # type: ignore
        except ImportError as exc:  # pragma: no cover - optional dependency
            raise RuntimeError("akshare is not installed. Run: pip install akshare") from exc
        self.ak = ak

    def stock_list(self, on_date: str | date) -> list[str]:
        df = self.ak.stock_info_a_code_name()
        codes = df["code"].astype(str).tolist()
        return [
            f"{code}.{'SH' if code.startswith(('6', '9')) else 'SZ'}"
            for code in codes
            if code.startswith(("0", "3", "6", "8", "9"))
        ]

    def daily_bars(self, symbol: str, start: str, end: str) -> list[Bar]:
        code = symbol.split(".")[0]
        df = self.ak.stock_zh_a_hist(
            symbol=code,
            period="daily",
            start_date=str(start).replace("-", ""),
            end_date=str(end).replace("-", ""),
            adjust="hfq",
        )
        bars: list[Bar] = []
        prev_close: float | None = None
        for _, row in df.iterrows():
            close = float(row["收盘"])
            down, up = limit_prices(prev_close or close, board_of(symbol))
            bars.append(
                Bar(
                    symbol=symbol,
                    dt=to_date(row["日期"]),
                    open=float(row["开盘"]),
                    high=float(row["最高"]),
                    low=float(row["最低"]),
                    close=close,
                    volume=float(row["成交量"]),
                    amount=float(row.get("成交额", 0) or 0),
                    adj_factor=1.0,
                    limit_up=up,
                    limit_down=down,
                    suspended=False,
                )
            )
            prev_close = close
        return bars
