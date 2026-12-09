"""Order management: risk check then forward to the broker adapter."""

from __future__ import annotations

from ..backtest.portfolio import Account
from ..common.models import Bar, Order
from .broker import BrokerAdapter
from .risk import RiskManager


class OrderManager:
    def __init__(self, broker: BrokerAdapter, risk: RiskManager):
        self.broker = broker
        self.risk = risk
        self.history: list[tuple[Order, bool, str]] = []

    def submit(self, order: Order, account: Account, bar: Bar | None) -> str | None:
        passed, reason = self.risk.check(order, account, bar)
        self.history.append((order, passed, reason))
        if not passed:
            return None
        return self.broker.place_order(order)
