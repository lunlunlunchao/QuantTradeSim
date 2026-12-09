"""Minimal FastAPI application.

Run with: uvicorn code.api.app:app --reload
"""

from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

from ..backtest.engine import Engine
from ..common.config import BacktestConfig
from ..data.pipeline.collector import load_market
from ..report.generator import generate_report
from ..strategy.examples.dual_ma import DualMaStrategy

PROJECT_ROOT = Path(__file__).resolve().parents[2]
app = FastAPI(title="QuantTrade API", version="0.1.0")


class RunRequest(BaseModel):
    start: str = "2023-01-01"
    end: str = "2023-12-31"
    fast: int = 5
    slow: int = 20
    data_dir: str = str(PROJECT_ROOT / "testData" / "MarketDataCache")
    output_dir: str = str(PROJECT_ROOT / "testData" / "ReportFiles")


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/backtest/run")
def run_backtest(req: RunRequest) -> dict:
    market = load_market(req.data_dir, req.start, req.end)
    if not market:
        raise HTTPException(status_code=404, detail="no cached market data; run the CLI collector first")
    cfg = BacktestConfig(start=req.start, end=req.end, data_dir=req.data_dir, output_dir=req.output_dir)
    strategy = DualMaStrategy(fast=req.fast, slow=req.slow)
    result = Engine(cfg, market, strategy).run()
    report = generate_report(result, req.output_dir)
    return {"metrics": result.metrics.to_dict(), "report": str(report)}
