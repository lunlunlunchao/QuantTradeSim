"""Strategy runtime context: point-in-time history, orders and logging."""

from __future__ import annotations

from datetime import date
from typing import Any

from ..common.config import BacktestConfig
from ..common.models import Bar, Fill, Order, Position, Signal
from ..common.utils import round_lot
from .portfolio import Account


class BacktestContext:
    """Exposed to strategies. History is always truncated to the current bar."""

    def __init__(self, cfg: BacktestConfig, account: Account, bars_by_symbol: dict[str, list[Bar]]):
        self.config = cfg
        self.account = account
        self._bars = bars_by_symbol
        self._idx = {symbol: 0 for symbol in bars_by_symbol}
        self._prices: dict[str, float] = {}
        self._pending: list[Order] = []
        self.all_orders: list[Order] = []
        self.signals: list[Signal] = []
        self.logs: list[str] = []
        self.current_dt: date | None = None
        self._seq = 0

    # ---- engine hooks -------------------------------------------------
    def set_date(self, dt: date) -> None:
        self.current_dt = dt

    def advance(self, symbol: str, bar: Bar) -> None:
        """Deliver one bar; from now on `get_history` may see it."""
        self._idx[symbol] = self._idx.get(symbol, 0) + 1
        self._prices[symbol] = bar.close

    @property
    def pending_orders(self) -> list[Order]:
        return self._pending

    def clear_pending(self) -> None:
        self._pending = []

    def on_fill(self, fill: Fill) -> None:
        self.log(f"FILL {fill.side} {fill.symbol} {fill.quantity}@{fill.price} fee={fill.fee:.2f}")

    # ---- strategy API -------------------------------------------------
    def get_history(self, symbol: str, field: str = "close", window: int = 20) -> list[float]:
        if window <= 0:
            return []
        data = self._bars.get(symbol, [])[: self._idx.get(symbol, 0)]
        if field == "close":
            values = [b.close for b in data]
        elif field == "open":
            values = [b.open for b in data]
        else:
            values = [float(getattr(b, field)) for b in data]
        return values[-window:]

    def position(self, symbol: str) -> Position:
        return self.account.position(symbol)

    def order_target_percent(self, symbol: str, percent: float, reason: str = "") -> Order | None:
        price = self._prices.get(symbol)
        equity = self.account.equity()
        if not price or price <= 0 or equity <= 0:
            return None
        target_value = equity * percent
        target_qty = round_lot(int(target_value / price), self.config.lot_size)
        return self._submit(symbol, target_qty, reason, percent)

    def order_target_value(self, symbol: str, value: float, reason: str = "") -> Order | None:
        equity = self.account.equity()
        if equity <= 0:
            return None
        return self.order_target_percent(symbol, value / equity, reason)

    def order_shares(self, symbol: str, shares: int, reason: str = "") -> Order | None:
        current = self.account.position(symbol).quantity
        return self._submit(symbol, current + shares, reason)

    def log(self, message: str, level: str = "INFO") -> None:
        self.logs.append(f"[{self.current_dt}] [{level}] {message}")

    # ---- internals ----------------------------------------------------
    def _submit(self, symbol: str, target_qty: int, reason: str, percent: float | None = None) -> Order | None:
        current = self.account.position(symbol).quantity
        delta = target_qty - current
        if delta > 0:
            side = "BUY"
            quantity = round_lot(delta, self.config.lot_size)
        else:
            side = "SELL"
            # Do not silently clamp to available shares: let the matcher
            # reject the order so T+1 violations are visible in the report.
            quantity = round_lot(-delta, self.config.lot_size)
        if quantity <= 0:
            return None

        self._seq += 1
        order = Order(
            id=f"O{self._seq:06d}",
            symbol=symbol,
            dt=self.current_dt,  # type: ignore[arg-type]
            side=side,
            quantity=quantity,
        )
        self._pending.append(order)
        self.all_orders.append(order)
        self.signals.append(
            Signal(
                symbol=symbol,
                dt=self.current_dt,  # type: ignore[arg-type]
                direction=side,
                reason=reason,
                target_percent=percent,
            )
        )
        self.log(f"SIGNAL {side} {symbol} {quantity} ({reason})")
        return order
