"""Generate a self-contained HTML report plus CSV/JSON artifacts."""

from __future__ import annotations

import csv
import html
import json
import os
from pathlib import Path

from ..backtest.engine import BacktestResult


def _svg_equity(values: list[float], width: int = 900, height: int = 260) -> str:
    if len(values) < 2:
        return "<p>Not enough data to draw the equity curve.</p>"
    low, high = min(values), max(values)
    span = (high - low) or 1.0
    points = []
    for i, value in enumerate(values):
        x = 50 + (width - 70) * i / (len(values) - 1)
        y = height - 35 - (height - 65) * (value - low) / span
        points.append(f"{x:.1f},{y:.1f}")
    grid = ""
    for frac in (0.0, 0.5, 1.0):
        y = height - 35 - (height - 65) * frac
        label = low + span * frac
        grid += (
            f'<line x1="50" y1="{y:.1f}" x2="{width-20}" y2="{y:.1f}" '
            f'stroke="#e5e7eb" stroke-width="1"/>'
            f'<text x="5" y="{y+4:.1f}" font-size="11" fill="#6b7280">{label:,.0f}</text>'
        )
    return (
        f'<svg viewBox="0 0 {width} {height}" width="100%" xmlns="http://www.w3.org/2000/svg">'
        f'<rect width="100%" height="100%" fill="white"/>{grid}'
        f'<polyline fill="none" stroke="#2563eb" stroke-width="2" points="{" ".join(points)}"/>'
        f"</svg>"
    )


def _pct(value: float) -> str:
    return f"{value * 100:.2f}%"


def _png_equity(values: list[float], path: Path) -> Path | None:
    """Save a standalone PNG chart when Pillow is available."""
    try:
        from PIL import Image, ImageDraw
    except ImportError:  # pragma: no cover - optional dependency
        return None

    width, height = 1000, 420
    image = Image.new("RGB", (width, height), "white")
    draw = ImageDraw.Draw(image)
    low, high = min(values), max(values)
    span = (high - low) or 1.0
    left, right, top, bottom = 80, width - 30, 50, height - 50

    draw.text((left, 15), "Equity Curve", fill=(17, 24, 39))
    for frac in (0.0, 0.5, 1.0):
        y = bottom - (bottom - top) * frac
        draw.line([(left, y), (right, y)], fill=(229, 231, 235), width=1)
        draw.text((5, y - 6), f"{low + span * frac:,.0f}", fill=(107, 114, 128))

    points = []
    for i, value in enumerate(values):
        x = left + (right - left) * i / max(1, len(values) - 1)
        y = bottom - (bottom - top) * (value - low) / span
        points.append((int(x), int(y)))
    if len(points) > 1:
        draw.line(points, fill=(37, 99, 235), width=2)

    draw.text((left, height - 28), values and f"start: {values[0]:,.0f}   end: {values[-1]:,.0f}", fill=(107, 114, 128))
    image.save(path)
    return path


METRIC_LABELS = {
    "start": "起始日期",
    "end": "结束日期",
    "trading_days": "交易日数",
    "initial_cash": "初始资金",
    "final_equity": "期末权益",
    "total_return": "累计收益",
    "annual_return": "年化收益",
    "max_drawdown": "最大回撤",
    "sharpe": "Sharpe",
    "sortino": "Sortino",
    "calmar": "Calmar",
    "trade_count": "成交笔数",
    "win_rate": "胜率",
    "profit_factor": "盈亏比",
    "turnover": "换手率",
}


def generate_report(result: BacktestResult, out_dir: str | os.PathLike[str]) -> Path:
    """Write artifacts into `out_dir` and return the HTML report path."""
    target = Path(out_dir)
    target.mkdir(parents=True, exist_ok=True)

    metrics = result.metrics.to_dict()
    with (target / "metrics.json").open("w", encoding="utf-8") as fh:
        json.dump(metrics, fh, ensure_ascii=False, indent=2)

    with (target / "equity.csv").open("w", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh)
        writer.writerow(["date", "cash", "equity", "positions"])
        for r in result.equity_curve:
            writer.writerow([r.dt.isoformat(), r.cash, r.equity, r.position_count])

    with (target / "trades.csv").open("w", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh)
        writer.writerow(["order_id", "date", "symbol", "side", "quantity", "price", "fee", "pnl"])
        for f in result.fills:
            writer.writerow(
                [f.order_id, f.dt.isoformat(), f.symbol, f.side, f.quantity, f.price, f.fee, f.pnl]
            )

    rows = ""
    for key, value in metrics.items():
        label = METRIC_LABELS.get(key, key)
        if key in ("total_return", "annual_return", "max_drawdown", "win_rate", "turnover"):
            display = _pct(value) if value is not None else "-"
        elif isinstance(value, float):
            display = f"{value:,.2f}"
        else:
            display = str(value)
        rows += f"<tr><th>{html.escape(label)}</th><td>{html.escape(display)}</td></tr>"

    trade_rows = "".join(
        "<tr><td>{dt}</td><td>{sym}</td><td>{side}</td><td>{qty}</td><td>{price:.2f}</td><td>{pnl}</td></tr>".format(
            dt=f.dt.isoformat(),
            sym=html.escape(f.symbol),
            side=f.side,
            qty=f.quantity,
            price=f.price,
            pnl=("-" if f.pnl is None else f"{f.pnl:,.2f}"),
        )
        for f in result.fills[:100]
    )

    equity_values = [r.equity for r in result.equity_curve]
    curve = _svg_equity(equity_values)
    chart_png = _png_equity(equity_values, target / "equity_curve.png")
    params = html.escape(json.dumps(result.params, ensure_ascii=False))

    document = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8"/>
<title>QuantTrade 回测报告 - {html.escape(result.strategy)}</title>
<style>
 body {{ font-family: -apple-system, "Segoe UI", "Microsoft YaHei", sans-serif; margin: 32px; color: #111827; }}
 h1 {{ font-size: 24px; }} h2 {{ font-size: 18px; margin-top: 32px; }}
 table {{ border-collapse: collapse; width: 100%; max-width: 900px; }}
 th, td {{ border: 1px solid #e5e7eb; padding: 8px 12px; text-align: left; font-size: 14px; }}
 th {{ background: #f9fafb; width: 220px; }}
 .meta {{ color: #6b7280; font-size: 13px; }}
 .warn {{ color: #b45309; font-size: 13px; }}
</style>
</head>
<body>
<h1>QuantTrade 回测报告</h1>
<p class="meta">策略: {html.escape(result.strategy)} | 参数: {params} | 区间: {metrics['start']} ~ {metrics['end']}</p>
<p class="warn">风险提示：历史回测不代表未来收益。请结合样本外验证与长期模拟盘结果判断。</p>
<h2>绩效摘要</h2>
<table>{rows}</table>
<h2>净值曲线</h2>
{curve}
<h2>成交明细（最多 100 笔）</h2>
<table><tr><th>日期</th><th>标的</th><th>方向</th><th>数量</th><th>价格</th><th>已实现盈亏</th></tr>{trade_rows}</table>
</body>
</html>"""

    report_path = target / "backtest_report.html"
    report_path.write_text(document, encoding="utf-8")
    return report_path
