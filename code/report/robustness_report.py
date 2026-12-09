"""HTML + chart artifacts for TC1 / TC2 / TC3 robustness results."""

from __future__ import annotations

import html
import os
import statistics
from pathlib import Path

from ..backtest.robustness import RobustnessRun
from . import charts
from .live_report import _daily_returns, _drawdown_series


def _equity(run: RobustnessRun) -> list[float]:
    return [r.equity for r in run.equity_curve]


def generate_robustness_report(
    tc1: RobustnessRun,
    tc2: list[RobustnessRun],
    tc3: list[RobustnessRun],
    out_dir: str | os.PathLike[str],
) -> Path:
    target = Path(out_dir)
    target.mkdir(parents=True, exist_ok=True)

    equity = _equity(tc1)
    charts.draw_multi_panel(
        target / "tc1.png",
        f"TC1 Full Backtest - {tc1.start} to {tc1.end}",
        [
            {"label": "Equity", "values": equity, "color": charts.COLORS[0]},
            {"label": "Drawdown", "values": _drawdown_series(equity), "color": charts.COLORS[1]},
            {
                "label": "Exposure",
                "values": [1.0 if r.position_count > 0 else 0.0 for r in tc1.equity_curve],
                "color": charts.COLORS[2],
            },
            {"label": "Daily Return", "values": _daily_returns(equity), "color": charts.COLORS[3], "bars": True},
        ],
    )

    charts.draw_overlay_curves(
        target / "tc2.png",
        f"TC2 - {len(tc2)} windows, same end date",
        [(run.label, _equity(run)) for run in tc2],
    )
    charts.draw_bar_series(
        target / "tc3.png",
        f"TC3 - {len(tc3)} rolling windows of equal length",
        [run.metrics.total_return for run in tc3],
    )

    def metric_row(run: RobustnessRun) -> str:
        m = run.metrics.to_dict()
        return (
            "<tr><td>{label}</td><td>{start}</td><td>{end}</td><td>{ret:+.2%}</td>"
            "<td>{dd:.2%}</td><td>{sharpe:.2f}</td><td>{trades}</td></tr>"
        ).format(
            label=html.escape(run.label),
            start=run.start,
            end=run.end,
            ret=m["total_return"],
            dd=m["max_drawdown"],
            sharpe=m["sharpe"],
            trades=m["trade_count"],
        )

    tc2_returns = [r.metrics.total_return for r in tc2]
    tc3_returns = [r.metrics.total_return for r in tc3]
    tc2_wins = sum(1 for r in tc2_returns if r > 0)
    tc3_wins = sum(1 for r in tc3_returns if r > 0)

    m1 = tc1.metrics.to_dict()
    document = f"""<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8"><title>TC1/TC2/TC3 稳健性报告</title>
<style>
 body {{ font-family: -apple-system, "Segoe UI", "Microsoft YaHei", sans-serif; margin: 28px; color: #111827; }}
 h1 {{ font-size: 24px; }} h2 {{ font-size: 18px; margin-top: 30px; }}
 table {{ border-collapse: collapse; width: 100%; }}
 th, td {{ border: 1px solid #e5e7eb; padding: 6px 10px; text-align: left; font-size: 13px; }}
 th {{ background: #f9fafb; }}
 img {{ border: 1px solid #e5e7eb; }}
</style></head><body>
<h1>TC1 / TC2 / TC3 稳健性分析</h1>
<h2>TC1 单次完整回测</h2>
<p>区间 {tc1.start} ~ {tc1.end} | 累计收益 {m1['total_return']:+.2%} | 年化 {m1['annual_return']:+.2%} | 最大回撤 {m1['max_drawdown']:.2%} | Sharpe {m1['sharpe']:.2f} | 交易 {m1['trade_count']} 笔</p>
<img src="tc1.png" width="100%">
<h2>TC2 相同结束日 · {len(tc2)} 个起点</h2>
<p>平均收益 {statistics.fmean(tc2_returns):+.2%} | 中位数 {statistics.median(tc2_returns):+.2%} | 最好 {max(tc2_returns):+.2%} | 最差 {min(tc2_returns):+.2%} | 正收益 {tc2_wins}/{len(tc2_returns)}</p>
<img src="tc2.png" width="100%">
<table><tr><th>编号</th><th>起始</th><th>结束</th><th>累计收益</th><th>最大回撤</th><th>Sharpe</th><th>交易数</th></tr>
{"".join(metric_row(r) for r in tc2)}</table>
<h2>TC3 相同长度滚动 · {len(tc3)} 个窗口</h2>
<p>平均收益 {statistics.fmean(tc3_returns):+.2%} | 中位数 {statistics.median(tc3_returns):+.2%} | 最好 {max(tc3_returns):+.2%} | 最差 {min(tc3_returns):+.2%} | 正收益 {tc3_wins}/{len(tc3_returns)}</p>
<img src="tc3.png" width="100%">
<table><tr><th>编号</th><th>起始</th><th>结束</th><th>累计收益</th><th>最大回撤</th><th>Sharpe</th><th>交易数</th></tr>
{"".join(metric_row(r) for r in tc3)}</table>
</body></html>"""

    report = target / "robustness_report.html"
    report.write_text(document, encoding="utf-8")
    return report
