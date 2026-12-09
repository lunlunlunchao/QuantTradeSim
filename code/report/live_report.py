"""Paper-trading dashboard: TC1-style live report for one or more strategies."""

from __future__ import annotations

import html
import os
from pathlib import Path

from ..backtest.engine import BacktestResult
from . import charts


def _reconstruct_positions(result: BacktestResult, last_prices: dict[str, float]) -> list[dict]:
    """Rebuild final holdings from the fill list (the engine keeps only fills)."""
    books: dict[str, dict] = {}
    for fill in result.fills:
        book = books.setdefault(fill.symbol, {"quantity": 0, "cost": 0.0})
        if fill.side == "BUY":
            book["cost"] = (book["cost"] * book["quantity"] + fill.amount + fill.fee) / (
                book["quantity"] + fill.quantity
            )
            book["quantity"] += fill.quantity
        else:
            book["quantity"] -= fill.quantity
            if book["quantity"] == 0:
                book["cost"] = 0.0

    rows = []
    for symbol, book in books.items():
        if book["quantity"] <= 0:
            continue
        price = last_prices.get(symbol, book["cost"])
        rows.append(
            {
                "symbol": symbol,
                "quantity": book["quantity"],
                "cost": book["cost"],
                "price": price,
                "pnl": (price - book["cost"]) * book["quantity"],
                "pnl_pct": (price / book["cost"] - 1) if book["cost"] else 0.0,
                "value": book["quantity"] * price,
            }
        )
    return rows


def _drawdown_series(equity: list[float]) -> list[float]:
    peak = equity[0] if equity else 0.0
    out = []
    for value in equity:
        peak = max(peak, value)
        out.append((peak - value) / peak if peak else 0.0)
    return out


def _daily_returns(equity: list[float]) -> list[float]:
    if len(equity) < 2:
        return []
    return [equity[i] / equity[i - 1] - 1 for i in range(1, len(equity))]


def _market_state(closes: list[float]) -> str:
    if len(closes) < 20:
        return "N/A"
    ma20 = sum(closes[-20:]) / 20
    last = closes[-1]
    if last > ma20 * 1.02:
        return "Bull"
    if last < ma20 * 0.98:
        return "Bear"
    return "Range"


def generate_live_dashboard(
    results: dict[str, BacktestResult],
    last_prices: dict[str, float],
    close_series: list[float],
    out_dir: str | os.PathLike[str],
) -> Path:
    target = Path(out_dir)
    target.mkdir(parents=True, exist_ok=True)
    state = _market_state(close_series)

    cards = ""
    panels_html = ""
    tables_html = ""

    for slug, result in results.items():
        metrics = result.metrics.to_dict()
        equity = [r.equity for r in result.equity_curve]
        holdings = _reconstruct_positions(result, last_prices)
        invested = sum(h["value"] for h in holdings)
        exposure = [1.0 if r.position_count > 0 else 0.0 for r in result.equity_curve]
        daily_pnl = equity[-1] - equity[-2] if len(equity) > 1 else 0.0

        chart_path = target / f"tc1_live_{slug}.png"
        charts.draw_multi_panel(
            chart_path,
            f"TC1 Live - {result.strategy}",
            [
                {"label": "Equity", "values": equity, "color": charts.COLORS[0]},
                {"label": "Drawdown", "values": _drawdown_series(equity), "color": charts.COLORS[1]},
                {"label": "Exposure", "values": exposure, "color": charts.COLORS[2]},
                {"label": "Daily Return", "values": _daily_returns(equity), "color": charts.COLORS[3], "bars": True},
            ],
        )

        def fmt_money(v: float) -> str:
            return f"¥{v:,.0f}"

        card = f"""
        <div class="card">
          <h2>{html.escape(result.strategy)}</h2>
          <div class="kpis">
            <div><span>{fmt_money(metrics['final_equity'])}</span><small>总资产</small></div>
            <div><span>{metrics['total_return'] * 100:+.2f}%</span><small>累计收益</small></div>
            <div><span>{fmt_money(daily_pnl)}</span><small>当日盈亏</small></div>
            <div><span>{fmt_money(metrics['initial_cash'])}</span><small>初始资金</small></div>
            <div><span>{len(holdings)}</span><small>持仓数量</small></div>
            <div><span>-{metrics['max_drawdown'] * 100:.2f}%</span><small>最大回撤</small></div>
            <div><span>{state}</span><small>市场状态</small></div>
            <div><span>{invested / metrics['final_equity'] * 100:.1f}%</span><small>目标仓位</small></div>
          </div>
          <p><a href="{html.escape(chart_path.name)}">TC1 标准报告图</a></p>
        </div>"""
        cards += card
        panels_html += f'<h2>{html.escape(result.strategy)} — TC1 图表</h2><img src="{html.escape(chart_path.name)}" width="100%">'

        holding_rows = "".join(
            "<tr><td>{sym}</td><td>{qty:,}</td><td>{cost:.3f}</td><td>{price:.3f}</td><td>{pnl:+,.0f}</td><td>{pct:+.2%}</td></tr>".format(
                sym=html.escape(h["symbol"]),
                qty=h["quantity"],
                cost=h["cost"],
                price=h["price"],
                pnl=h["pnl"],
                pct=h["pnl_pct"],
            )
            for h in holdings
        )
        stop_rows = "".join(
            "<tr><td>{dt}</td><td>{sym}</td><td>{side}</td><td>{qty:,}</td><td>{price:.3f}</td><td>{reason}</td><td>{pnl:+.2%}</td></tr>".format(
                dt=f.dt.isoformat(),
                sym=html.escape(f.symbol),
                side=f.side,
                qty=f.quantity,
                price=f.price,
                reason="累计亏损>7%" if f.pnl is not None and f.pnl < 0 else "调仓",
                pnl=(f.pnl or 0) / max(1, f.amount),
            )
            for f in result.fills
            if f.side == "SELL"
        )
        nav_rows = "".join(
            "<tr><td>{dt}</td><td>{eq:,.0f}</td><td>{ret:+.2%}</td></tr>".format(
                dt=r.dt.isoformat(), eq=r.equity, ret=r.equity / metrics["initial_cash"] - 1
            )
            for r in result.equity_curve[-100:]
        )
        trade_rows = "".join(
            "<tr><td>{dt}</td><td>{sym}</td><td>{side}</td><td>{qty:,}</td><td>{price:.3f}</td><td>{fee:.2f}</td></tr>".format(
                dt=f.dt.isoformat(),
                sym=html.escape(f.symbol),
                side=f.side,
                qty=f.quantity,
                price=f.price,
                fee=f.fee,
            )
            for f in result.fills[-100:]
        )
        tables_html += f"""
        <h2>{html.escape(result.strategy)} — 当前持仓</h2>
        <table><tr><th>股票</th><th>数量</th><th>成本</th><th>现价</th><th>盈亏</th><th>盈亏%</th></tr>{holding_rows}</table>
        <h2>{html.escape(result.strategy)} — 卖出/止损记录</h2>
        <table><tr><th>日期</th><th>股票</th><th>方向</th><th>数量</th><th>价格</th><th>原因</th><th>收益率</th></tr>{stop_rows}</table>
        <h2>{html.escape(result.strategy)} — 最近交易</h2>
        <table><tr><th>日期</th><th>股票</th><th>方向</th><th>数量</th><th>价格</th><th>费用</th></tr>{trade_rows}</table>
        <h2>{html.escape(result.strategy)} — 净值历史（最近100日）</h2>
        <table><tr><th>日期</th><th>总资产</th><th>收益率</th></tr>{nav_rows}</table>
        """

    document = f"""<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8">
<title>QuantTrade 实盘模拟看板</title>
<style>
 body {{ font-family: -apple-system, "Segoe UI", "Microsoft YaHei", sans-serif; margin: 28px; color: #111827; }}
 h1 {{ font-size: 24px; }} h2 {{ font-size: 18px; margin-top: 30px; }}
 .cards {{ display: flex; flex-wrap: wrap; gap: 16px; }}
 .card {{ border: 1px solid #e5e7eb; border-radius: 8px; padding: 16px; flex: 1 1 420px; }}
 .kpis {{ display: grid; grid-template-columns: repeat(4, 1fr); gap: 10px; }}
 .kpis div {{ background: #f9fafb; border-radius: 6px; padding: 10px; }}
 .kpis span {{ display: block; font-size: 18px; font-weight: 600; }}
 .kpis small {{ color: #6b7280; }}
 table {{ border-collapse: collapse; width: 100%; margin-bottom: 20px; }}
 th, td {{ border: 1px solid #e5e7eb; padding: 6px 10px; text-align: left; font-size: 13px; }}
 th {{ background: #f9fafb; }}
</style></head><body>
<h1>🧊 QuantTrade 实盘模拟看板（历史重放）</h1>
<div class="cards">{cards}</div>
{panels_html}
{tables_html}
</body></html>"""

    report = target / "live_dashboard.html"
    report.write_text(document, encoding="utf-8")
    return report
