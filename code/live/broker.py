"""Broker adapter contract. No real trading is implemented in this version."""

from __future__ import annotations

from typing import Protocol

from ..common.models import Order


class BrokerAdapter(Protocol):
    name: str

    def place_order(self, order: Order) -> str:
        """Return a broker-side order id."""
        ...

    def cancel_order(self, broker_order_id: str) -> bool:
        ...

    def query_account(self) -> dict:
        ...

    def query_positions(self) -> dict:
        ...


class PaperBroker:
    """Placeholder that logs orders instead of sending them anywhere."""

    name = "paper"

    def __init__(self):
        self.orders: dict[str, Order] = {}

    def place_order(self, order: Order) -> str:
        broker_id = f"PAPER-{order.id}"
        self.orders[broker_id] = order
        return broker_id

    def cancel_order(self, broker_order_id: str) -> bool:
        return self.orders.pop(broker_order_id, None) is not None

    def query_account(self) -> dict:
        return {"mode": "paper", "order_count": len(self.orders)}

    def query_positions(self) -> dict:
        return {}
