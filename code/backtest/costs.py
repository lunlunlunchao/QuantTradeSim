"""Trading costs and slippage."""

from __future__ import annotations

from ..common.config import BacktestConfig
from ..common.utils import is_etf


def apply_slippage(price: float, side: str, slippage_bp: float) -> float:
    """Buy higher, sell lower. `slippage_bp` is in basis points (1bp = 0.01%)."""
    factor = slippage_bp / 10_000.0
    if side == "BUY":
        return price * (1 + factor)
    if side == "SELL":
        return price * (1 - factor)
    return price


def calc_fee(side: str, amount: float, cfg: BacktestConfig, symbol: str = "") -> float:
    """Commission + stamp duty (sell only, ETF-exempt) + transfer fee."""
    if amount <= 0:
        return 0.0
    commission = max(amount * cfg.commission_rate, cfg.min_commission)
    stamp_exempt = cfg.etf_stamp_exempt and is_etf(symbol)
    stamp = amount * cfg.stamp_duty_rate if side == "SELL" and not stamp_exempt else 0.0
    transfer = amount * cfg.transfer_fee_rate
    return commission + stamp + transfer
