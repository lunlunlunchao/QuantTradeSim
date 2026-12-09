"""Trading costs and slippage."""

from __future__ import annotations

from ..common.config import BacktestConfig


def apply_slippage(price: float, side: str, slippage_bp: float) -> float:
    """Buy higher, sell lower. `slippage_bp` is in basis points (1bp = 0.01%)."""
    factor = slippage_bp / 10_000.0
    if side == "BUY":
        return price * (1 + factor)
    if side == "SELL":
        return price * (1 - factor)
    return price


def calc_fee(side: str, amount: float, cfg: BacktestConfig) -> float:
    """Commission + stamp duty (sell only) + transfer fee."""
    if amount <= 0:
        return 0.0
    commission = max(amount * cfg.commission_rate, cfg.min_commission)
    stamp = amount * cfg.stamp_duty_rate if side == "SELL" else 0.0
    transfer = amount * cfg.transfer_fee_rate
    return commission + stamp + transfer
