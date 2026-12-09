"""TC1 / TC2 / TC3 robustness analysis.

TC1: one complete backtest over the full window.
TC2: N windows with the same end date but progressively later starts.
TC3: N windows of the same length sliding forward through the sample.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from typing import Callable

from ..common.config import BacktestConfig
from ..common.models import Bar, DailyRecord
from ..strategy.base import Strategy
from .engine import BacktestResult, Engine
from .metrics import Metrics


@dataclass
class RobustnessRun:
    label: str
    start: str
    end: str
    metrics: Metrics
    equity_curve: list[DailyRecord]


def _trading_dates(market: dict[str, list[Bar]], cfg: BacktestConfig) -> list:
    first, last = cfg.start, cfg.end
    return sorted(
        {
            bar.dt
            for bars in market.values()
            for bar in bars
            if first <= bar.dt.isoformat() <= last
        }
    )


def _run_window(
    market: dict[str, list[Bar]],
    cfg: BacktestConfig,
    factory: Callable[[], Strategy],
    start,
    end,
    label: str,
) -> RobustnessRun:
    window_cfg = replace(cfg, start=start.isoformat(), end=end.isoformat())
    result: BacktestResult = Engine(window_cfg, market, factory()).run()
    return RobustnessRun(
        label=label,
        start=start.isoformat(),
        end=end.isoformat(),
        metrics=result.metrics,
        equity_curve=result.equity_curve,
    )


def run_robustness(
    cfg: BacktestConfig,
    market: dict[str, list[Bar]],
    factory: Callable[[], Strategy],
    tc2_count: int = 20,
    tc2_step: int = 5,
    tc3_count: int = 40,
    tc3_duration: int = 252,
    tc3_step: int = 5,
) -> tuple[RobustnessRun, list[RobustnessRun], list[RobustnessRun]]:
    dates = _trading_dates(market, cfg)
    if len(dates) < tc3_duration + 20:
        raise ValueError("not enough trading days for robustness analysis")

    tc1 = _run_window(market, cfg, factory, dates[0], dates[-1], "TC1 full")

    tc2: list[RobustnessRun] = []
    for i in range(tc2_count):
        offset = i * tc2_step
        if offset >= len(dates) - 20:
            break
        tc2.append(
            _run_window(market, cfg, factory, dates[offset], dates[-1], f"TC2-{i + 1}")
        )

    tc3: list[RobustnessRun] = []
    for i in range(tc3_count):
        start_i = i * tc3_step
        end_i = start_i + tc3_duration - 1
        if end_i >= len(dates):
            break
        tc3.append(
            _run_window(market, cfg, factory, dates[start_i], dates[end_i], f"TC3-{i + 1}")
        )

    return tc1, tc2, tc3
