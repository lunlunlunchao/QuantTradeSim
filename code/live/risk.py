"""Pre-trade risk checks shared by paper and future live trading."""

from __future__ import annotations

from dataclasses import dataclass

from ..backtest.portfolio import Account
from ..common.models import Bar, Order


@dataclass
class RiskLimits:
    max_single_position: float = 0.20   # 单票仓位上限
    max_total_position: float = 0.95   # 总仓位上限
    max_daily_loss: float = 0.03       # 单日亏损限额
    forbid_st: bool = True
    forbid_limit_up_buy: bool = True
    blacklist: tuple[str, ...] = ()


class RiskManager:
    def __init__(self, limits: RiskLimits | None = None):
        self.limits = limits or RiskLimits()
        self.day_start_equity: float | None = None

    def start_day(self, account: Account) -> None:
        self.day_start_equity = account.equity()

    def check(self, order: Order, account: Account, bar: Bar | None) -> tuple[bool, str]:
        limits = self.limits
        if order.symbol in limits.blacklist:
            return False, "symbol in blacklist"
        if limits.forbid_st and "ST" in order.symbol.upper():
            return False, "ST symbol"

        equity = account.equity()
        if equity <= 0:
            return False, "invalid equity"
        if self.day_start_equity and self.day_start_equity > 0:
            if (equity - self.day_start_equity) / self.day_start_equity < -limits.max_daily_loss:
                return False, "daily loss limit breached"

        if order.side == "BUY":
            if limits.forbid_limit_up_buy and bar and bar.limit_up and bar.open >= bar.limit_up - 1e-9:
                return False, "limit up"
            proposed = account.position(order.symbol).market_value + order.quantity * (bar.open if bar else 0)
            if proposed / equity > limits.max_single_position:
                return False, "single position limit"
            invested = sum(p.market_value for p in account.positions.values())
            if (invested + order.quantity * (bar.open if bar else 0)) / equity > limits.max_total_position:
                return False, "total position limit"
        return True, ""
