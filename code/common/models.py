"""Core domain models shared by every module.

All timestamps are `datetime.date`. A `Bar` only represents information that
was knowable at the end of that trading day; limit prices are pre-computed by
the data source so the backtester can model A-share trading rules.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Optional


@dataclass(frozen=True)
class Bar:
    """One OHLCV bar for one symbol on one trading day."""

    symbol: str
    dt: date
    open: float
    high: float
    low: float
    close: float
    volume: float
    amount: float = 0.0
    adj_factor: float = 1.0
    limit_up: Optional[float] = None
    limit_down: Optional[float] = None
    suspended: bool = False

    @property
    def typical_price(self) -> float:
        return (self.high + self.low + self.close) / 3.0


@dataclass
class Signal:
    """Signal emitted by a strategy. Signals are intents, not orders."""

    symbol: str
    dt: date
    direction: str  # BUY / SELL
    strength: float = 1.0
    reason: str = ""
    target_percent: Optional[float] = None


@dataclass
class Order:
    """Order created by the strategy and executed on the next bar."""

    id: str
    symbol: str
    dt: date
    side: str  # BUY / SELL
    quantity: int
    limit_price: Optional[float] = None
    status: str = "PENDING"  # PENDING / FILLED / REJECTED
    reason: str = ""


@dataclass
class Fill:
    """Executed trade, including fees and (for sells) realised PnL."""

    order_id: str
    symbol: str
    dt: date
    side: str
    quantity: int
    price: float
    fee: float
    pnl: Optional[float] = None

    @property
    def amount(self) -> float:
        return self.quantity * self.price


@dataclass
class Position:
    """Position with T+1 settlement: `available` excludes today's buys."""

    symbol: str
    quantity: int = 0
    available: int = 0
    avg_cost: float = 0.0
    last_price: float = 0.0

    @property
    def market_value(self) -> float:
        return self.quantity * self.last_price

    @property
    def floating_pnl(self) -> float:
        return (self.last_price - self.avg_cost) * self.quantity


@dataclass
class DailyRecord:
    """End-of-day account snapshot used to build the equity curve."""

    dt: date
    cash: float
    equity: float
    position_count: int
