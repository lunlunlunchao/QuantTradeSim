"""DataSource interface. Every adapter implements the same contract."""

from __future__ import annotations

from abc import ABC, abstractmethod
from datetime import date
from typing import Any

from ...common.models import Bar
from ...common.utils import trading_dates


class DataSource(ABC):
    name = "base"

    @abstractmethod
    def stock_list(self, on_date: str | date) -> list[str]:
        """Symbols that were tradable on `on_date` (no future constituents)."""
        raise NotImplementedError

    @abstractmethod
    def daily_bars(self, symbol: str, start: str, end: str) -> list[Bar]:
        raise NotImplementedError

    def trade_calendar(self, start: str, end: str) -> list[date]:
        return trading_dates(start, end)

    def financials(self, symbol: str) -> list[dict[str, Any]]:
        raise NotImplementedError("Financial data is not available in this source")

    def index_members(self, index_code: str, on_date: str | date) -> list[str]:
        raise NotImplementedError("Historical index members are not available in this source")
