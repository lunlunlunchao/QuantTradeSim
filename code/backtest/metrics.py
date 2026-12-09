"""Performance statistics computed from the daily equity curve and fills."""

from __future__ import annotations

import math
import statistics
from dataclasses import dataclass, asdict
from typing import Any

from ..common.models import DailyRecord, Fill
from ..common.utils import max_drawdown


@dataclass
class Metrics:
    start: str
    end: str
    trading_days: int
    initial_cash: float
    final_equity: float
    total_return: float
    annual_return: float
    max_drawdown: float
    sharpe: float
    sortino: float
    calmar: float
    trade_count: int
    win_rate: float
    profit_factor: float
    turnover: float

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        for key, value in data.items():
            if isinstance(value, float) and not math.isfinite(value):
                data[key] = None
        return data


def compute_metrics(
    records: list[DailyRecord],
    fills: list[Fill],
    initial_cash: float,
    periods_per_year: int = 252,
) -> Metrics:
    if not records:
        raise ValueError("empty equity curve")

    equity = [r.equity for r in records]
    final = equity[-1]
    returns = [equity[i] / equity[i - 1] - 1 for i in range(1, len(equity)) if equity[i - 1] > 0]

    total_return = final / initial_cash - 1
    years = len(records) / periods_per_year
    annual_return = (final / initial_cash) ** (1 / years) - 1 if years > 0 and final > 0 else 0.0

    mean = statistics.fmean(returns) if returns else 0.0
    std = statistics.stdev(returns) if len(returns) > 1 else 0.0
    sharpe = mean / std * math.sqrt(periods_per_year) if std > 0 else 0.0

    downside = [min(r, 0.0) for r in returns]
    dstd = statistics.stdev(downside) if len(downside) > 1 else 0.0
    sortino = mean / dstd * math.sqrt(periods_per_year) if dstd > 0 else 0.0

    mdd, _, _ = max_drawdown(equity)
    calmar = annual_return / mdd if mdd > 0 else 0.0

    sell_pnls = [f.pnl for f in fills if f.side == "SELL" and f.pnl is not None]
    wins = [p for p in sell_pnls if p > 0]
    losses = [p for p in sell_pnls if p < 0]
    win_rate = len(wins) / len(sell_pnls) if sell_pnls else 0.0
    profit_factor = sum(wins) / abs(sum(losses)) if losses else (math.inf if wins else 0.0)
    turnover = sum(f.amount for f in fills) / statistics.fmean(equity) if equity else 0.0

    return Metrics(
        start=records[0].dt.isoformat(),
        end=records[-1].dt.isoformat(),
        trading_days=len(records),
        initial_cash=initial_cash,
        final_equity=final,
        total_return=total_return,
        annual_return=annual_return,
        max_drawdown=mdd,
        sharpe=sharpe,
        sortino=sortino,
        calmar=calmar,
        trade_count=len(fills),
        win_rate=win_rate,
        profit_factor=profit_factor,
        turnover=turnover,
    )
