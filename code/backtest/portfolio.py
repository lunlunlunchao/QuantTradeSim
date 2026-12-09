"""Cash, positions and T+1 settlement."""

from __future__ import annotations

from ..common.models import Fill, Position


class Account:
    def __init__(self, cash: float):
        self.initial_cash = cash
        self.cash = cash
        self.positions: dict[str, Position] = {}

    def position(self, symbol: str) -> Position:
        return self.positions.get(symbol, Position(symbol=symbol))

    def release_t1(self) -> None:
        """Shares bought yesterday become sellable at the start of the day."""
        for pos in self.positions.values():
            pos.available = pos.quantity

    def update_prices(self, prices: dict[str, float]) -> None:
        for symbol, price in prices.items():
            pos = self.positions.get(symbol)
            if pos:
                pos.last_price = price

    def apply_fill(self, fill: Fill) -> None:
        pos = self.positions.setdefault(fill.symbol, Position(symbol=fill.symbol))
        amount = fill.quantity * fill.price

        if fill.side == "BUY":
            self.cash -= amount + fill.fee
            old_cost = pos.avg_cost * pos.quantity
            pos.avg_cost = (old_cost + amount + fill.fee) / (pos.quantity + fill.quantity)
            pos.quantity += fill.quantity
            # `available` is intentionally unchanged: A-share T+1.
        else:
            fill.pnl = (fill.price - pos.avg_cost) * fill.quantity - fill.fee
            self.cash += amount - fill.fee
            pos.quantity -= fill.quantity
            pos.available = max(0, pos.available - fill.quantity)
            if pos.quantity == 0:
                pos.avg_cost = 0.0

        pos.last_price = fill.price

    def equity(self) -> float:
        return self.cash + sum(p.market_value for p in self.positions.values())
