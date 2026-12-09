"""CLI entry point: collect data -> run backtest -> generate report.

Examples (from the QuantTrade root directory):
  python -m code.run_backtest
  python -m code.run_backtest --env simulation --source akshare --start 2024-01-01 --end 2024-06-30
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from code.backtest.engine import Engine  # noqa: E402
from code.common.config import BacktestConfig  # noqa: E402
from code.data.pipeline.collector import collect_daily, load_market  # noqa: E402
from code.data.sources.eastmoney_source import EastmoneySource  # noqa: E402
from code.data.sources.mock_source import DEFAULT_SYMBOLS, MockSource  # noqa: E402
from code.report.generator import generate_report  # noqa: E402
from code.strategy.examples.baseline import BaselineBuyHoldStrategy  # noqa: E402
from code.strategy.examples.dual_ma import DualMaStrategy  # noqa: E402

ENV_DIRS = {"test": "testData", "simulation": "simulationData"}


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="QuantTrade backtest runner")
    parser.add_argument("--env", choices=sorted(ENV_DIRS), default="test", help="where to read/write run artifacts")
    parser.add_argument("--source", choices=["mock", "akshare", "eastmoney"], default="mock")
    parser.add_argument("--strategy", choices=["dual_ma", "baseline"], default="dual_ma")
    parser.add_argument("--symbols", nargs="+", default=None)
    parser.add_argument("--cache-file", default=None, help="cached Eastmoney JSON payload")
    parser.add_argument("--start", default="2023-01-01")
    parser.add_argument("--end", default="2023-12-31")
    parser.add_argument("--initial-cash", type=float, default=1_000_000.0)
    parser.add_argument("--fast", type=int, default=5)
    parser.add_argument("--slow", type=int, default=20)
    parser.add_argument("--target-percent", type=float, default=0.9)
    parser.add_argument("--refresh-data", action="store_true", help="ignore cached bars and refetch")
    parser.add_argument("--data-dir", default=None)
    parser.add_argument("--output-dir", default=None)
    return parser.parse_args(argv)


def _resolve(path: str | None, fallback: Path) -> Path:
    candidate = Path(path).expanduser() if path else fallback
    return candidate if candidate.is_absolute() else PROJECT_ROOT / candidate


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    root = PROJECT_ROOT / ENV_DIRS[args.env]
    data_dir = _resolve(args.data_dir, root / "MarketDataCache")
    output_dir = _resolve(args.output_dir, root / "ReportFiles")

    symbols = args.symbols or (
        ["510300.SH"] if args.strategy == "baseline" or args.source == "eastmoney" else DEFAULT_SYMBOLS
    )

    if args.source == "mock":
        source = MockSource(symbols=symbols)
    elif args.source == "eastmoney":
        source = EastmoneySource(payload_path=args.cache_file, symbols=symbols)
    else:
        from code.data.sources.akshare_source import AkShareSource  # noqa: E402

        source = AkShareSource()

    collect_daily(source, symbols, args.start, args.end, data_dir, refresh=args.refresh_data)
    market = load_market(data_dir, args.start, args.end, symbols)
    if not market:
        print("No market data available.", file=sys.stderr)
        return 1

    cfg = BacktestConfig(
        start=args.start,
        end=args.end,
        initial_cash=args.initial_cash,
        data_dir=str(data_dir),
        output_dir=str(output_dir),
    )
    if args.strategy == "baseline":
        strategy = BaselineBuyHoldStrategy(target_percent=args.target_percent)
    else:
        strategy = DualMaStrategy(fast=args.fast, slow=args.slow, target_percent=args.target_percent)
    result = Engine(cfg, market, strategy).run()
    report = generate_report(result, output_dir)

    print(json.dumps(result.metrics.to_dict(), ensure_ascii=False, indent=2))
    print(f"\nReport: {report}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
