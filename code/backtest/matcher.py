"""Order matching with A-share constraints: T+1, limit up/down, suspension, lots."""

from __future__ import annotations

from typing import Optional

from ..common.config import BacktestConfig
from ..common.models import Bar, Fill, Order
from ..common.utils import round_lot
from .costs import apply_slippage, calc_fee
from .portfolio import Account


class Matcher:
    def __init__(self, cfg: BacktestConfig):
        self.cfg = cfg

    def match(self, order: Order, bar: Optional[Bar], account: Account) -> tuple[Optional[Fill], str]:
        if bar is None:
            return None, "no bar on execution date"
        if bar.suspended:
            return None, "suspended"

        if order.side == "BUY" and bar.limit_up is not None and bar.open >= bar.limit_up - 1e-9:
            return None, "limit up - cannot buy"
        if order.side == "SELL" and bar.limit_down is not None and bar.open <= bar.limit_down + 1e-9:
            return None, "limit down - cannot sell"

        price = apply_slippage(bar.open, order.side, self.cfg.slippage_bp)
        if bar.limit_up is not None:
            price = min(price, bar.limit_up)
        if bar.limit_down is not None:
            price = max(price, bar.limit_down)

        quantity = round_lot(order.quantity, self.cfg.lot_size)

        if order.side == "BUY":
            while quantity > 0:
                fee = calc_fee("BUY", quantity * price, self.cfg, order.symbol)
                if quantity * price + fee <= account.cash + 1e-9:
                    break
                quantity -= self.cfg.lot_size
            if quantity <= 0:
                return None, "insufficient cash"
        else:
            available = account.position(order.symbol).available
            quantity = min(quantity, available)
            if quantity <= 0:
                return None, "no available shares (T+1)"

        fee = calc_fee(order.side, quantity * price, self.cfg, order.symbol)
        fill = Fill(
            order_id=order.id,
            symbol=order.symbol,
            dt=bar.dt,
            side=order.side,
            quantity=quantity,
            price=round(price, 3),
            fee=fee,
        )
        account.apply_fill(fill)
        return fill, ""
