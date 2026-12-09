"""Run TC1/TC2/TC3 robustness analysis for both strategies."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from code.backtest.robustness import run_robustness  # noqa: E402
from code.common.config import BacktestConfig  # noqa: E402
from code.data.pipeline.collector import load_market  # noqa: E402
from code.report.robustness_report import generate_robustness_report  # noqa: E402
from code.strategy.examples.baseline import BaselineBuyHoldStrategy  # noqa: E402
from code.strategy.examples.mean_reversion import MeanReversionStrategy  # noqa: E402

DEFAULT_DATA = PROJECT_ROOT / "testData" / "均线回归测试" / "baseline" / "MarketDataCache"
DEFAULT_OUTPUT = PROJECT_ROOT / "testData" / "均线回归测试" / "robustness"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="QuantTrade TC1/TC2/TC3 robustness runner")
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
    factories = {
        "baseline": lambda: BaselineBuyHoldStrategy(target_percent=0.999),
        "mean_reversion": lambda: MeanReversionStrategy(),
    }

    summary = {}
    for slug, factory in factories.items():
        tc1, tc2, tc3 = run_robustness(cfg, market, factory)
        report = generate_robustness_report(tc1, tc2, tc3, Path(args.output_dir) / slug)
        summary[slug] = {
            "tc1": tc1.metrics.to_dict(),
            "tc2_runs": len(tc2),
            "tc3_runs": len(tc3),
            "tc2_mean_return": sum(r.metrics.total_return for r in tc2) / len(tc2),
            "tc3_mean_return": sum(r.metrics.total_return for r in tc3) / len(tc3),
            "report": str(report),
        }

    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
