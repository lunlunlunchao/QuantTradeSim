"""Run both strategies in paper-trading (historical replay) mode and build the TC1 dashboard."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from code.backtest.engine import Engine  # noqa: E402
from code.common.config import BacktestConfig  # noqa: E402
from code.data.pipeline.collector import load_market  # noqa: E402
from code.report.live_report import generate_live_dashboard  # noqa: E402
from code.strategy.examples.baseline import BaselineBuyHoldStrategy  # noqa: E402
from code.strategy.examples.mean_reversion import MeanReversionStrategy  # noqa: E402

DEFAULT_DATA = PROJECT_ROOT / "testData" / "均线回归测试" / "baseline" / "MarketDataCache"
DEFAULT_OUTPUT = PROJECT_ROOT / "simulationData" / "均线回归测试" / "live"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="QuantTrade paper-trading dashboard")
    parser.add_argument("--start", default="2023-06-01")
    parser.add_argument("--end", default="2026-12-31")
    parser.add_argument("--initial-cash", type=float, default=1_000_000.0)
    parser.add_argument("--data-dir", default=str(DEFAULT_DATA))
    parser.add_argument("--output-dir", default=str(DEFAULT_OUTPUT))
    args = parser.parse_args(argv)

    market = load_market(args.data_dir, args.start, args.end)
    if not market:
        print("No market data found.", file=sys.stderr)
        return 1

    cfg = BacktestConfig(start=args.start, end=args.end, initial_cash=args.initial_cash)
    strategies = {
        "baseline": BaselineBuyHoldStrategy(target_percent=0.999),
        "mean_reversion": MeanReversionStrategy(),
    }
    results = {slug: Engine(cfg, market, strategy).run() for slug, strategy in strategies.items()}

    last_prices = {symbol: bars[-1].close for symbol, bars in market.items()}
    close_series = [bar.close for bar in sorted(market["510300.SH"], key=lambda b: b.dt)]

    report = generate_live_dashboard(results, last_prices, close_series, args.output_dir)
    summary = {slug: result.metrics.to_dict() for slug, result in results.items()}
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    print(f"\nDashboard: {report}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
