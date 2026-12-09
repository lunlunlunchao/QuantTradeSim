# QuantTrade 快速上手

## 目录结构

```
QuantTrade/
├── code/                       # Python 源码
│   ├── common/                 # 配置、数据模型、工具函数
│   ├── data/                   # 数据采集模块
│   │   ├── sources/            # 数据源适配器 (mock / akshare)
│   │   ├── storage/            # CSV 存储
│   │   └── pipeline/           # 采集与校验任务
│   ├── strategy/               # 策略编辑分析模块
│   │   ├── base.py             # 策略基类
│   │   └── examples/           # 示例策略
│   ├── backtest/               # 历史回测模块
│   │   ├── engine.py           # 事件驱动主循环
│   │   ├── matcher.py          # A股撮合规则 (T+1/涨跌停/停牌/整手)
│   │   ├── costs.py            # 佣金/印花税/过户费/滑点
│   │   ├── portfolio.py        # 账户与持仓
│   │   ├── metrics.py          # 绩效指标
│   │   └── context.py          # 策略运行时上下文
│   ├── live/                   # 实盘模拟模块 (骨架)
│   │   ├── gateway.py          # 行情网关 / 历史重放
│   │   ├── risk.py             # 风控规则
│   │   ├── oms.py              # 订单管理
│   │   └── broker.py           # 券商接口预留 (仅 PaperBroker)
│   ├── report/                 # 报告生成模块
│   ├── api/                    # FastAPI 接口
│   └── run_backtest.py         # CLI 入口
├── doc/                        # 文档
├── simulationData/             # 模拟盘运行产物
│   ├── MarketDataCache/        # 行情缓存
│   ├── ReportFiles/            # 生成的报告
│   └── TestRunResult/          # 模拟运行结果
└── testData/                   # 回测/测试产物
    ├── MarketDataCache/
    ├── ReportFiles/
    └── TestRunResult/
```

`test` 与 `simulation` 两套数据目录刻意分离，避免测试运行污染模拟盘状态。

## 运行一次回测

在 `QuantTrade` 根目录执行：

```powershell
python -m code.run_backtest
```

使用真实数据（需先安装 akshare）：

```powershell
pip install -r code\requirements.txt
python -m code.run_backtest --source akshare --symbols 000001.SZ 600000.SH --start 2024-01-01 --end 2024-06-30
```

运行模拟环境：

```powershell
python -m code.run_backtest --env simulation
```

输出位置：`testData/ReportFiles/backtest_report.html`、`metrics.json`、`equity.csv`、`trades.csv`。

## 关键约定

1. **信号在当根 bar 收盘产生，下一根 bar 开盘成交**，杜绝同 bar 未来函数。
2. **`ctx.get_history()` 只会返回当前 bar 及之前的数据**，策略看不到未来。
3. **T+1**：当日买入不可当日卖出；撮合器会检查 `Position.available`。
4. **涨跌停**：涨停买不到、跌停卖不出；停牌跳过。
5. **费用**：佣金万2.5且最低5元、卖出印花税0.05%、过户费0.001%、滑点5bp，全部可在 `BacktestConfig` 修改。

## 编写自己的策略

继承 `Strategy` 并实现 `on_bar`：

```python
from code.strategy.base import Strategy

class MyStrategy(Strategy):
    def on_bar(self, ctx, bar):
        closes = ctx.get_history(bar.symbol, "close", 20)
        if len(closes) == 20 and bar.close > max(closes[:-1]):
            ctx.order_target_percent(bar.symbol, 0.5, reason="breakout")
```

然后在 `code/run_backtest.py` 中替换 `DualMaStrategy` 即可。

## 当前版本的边界

- 示例策略按**单标的 90%** 目标仓位下单；多标的组合时请调低 `--target-percent` 或自行加入组合级仓位分配。
- 仅日线级别；分钟线与 tick 尚未实现。
- 财务数据、历史指数成分股、停牌/涨跌停真实状态尚未接入。
- AkShare 使用后复权价格，涨跌停价为近似值；生产环境应存原始价格 + 复权因子。
- 模拟盘为骨架，未接入实时行情和券商通道。
- 回测结果不构成投资建议，历史收益不代表未来。

## 第一个策略：均线回归测试（基准策略）

基准策略 `BaselineBuyHoldStrategy` 不做择时：首个信号日后第二个交易日开盘全仓买入 `510300.SH` 沪深300ETF，之后一直持有。它是后续均线回归策略必须跑赢的参照物。

数据来自东方财富日线接口（前复权），缓存于 `testData/均线回归测试/baseline/raw/`；通过 `--cache-file` 读取，避免运行环境的网络限制。

```powershell
python -m code.run_backtest `
  --source eastmoney --strategy baseline `
  --symbols 510300.SH `
  --start 2023-06-01 --end 2026-12-31 `
  --initial-cash 1000000 --target-percent 0.999 `
  --cache-file 'testData/均线回归测试/baseline/raw/510300_eastmoney.json' `
  --data-dir 'testData/均线回归测试/baseline/MarketDataCache' `
  --output-dir 'testData/均线回归测试/baseline' `
  --refresh-data
```

产物：
- `trades.csv` — 成交记录（基准策略只有 1 笔买入）
- `equity.csv` — 逐日账户权益
- `equity_curve.png` — 收益率曲线图
- `backtest_report.html` — 完整报告
- `metrics.json` — 绩效指标

计费说明：ETF 交易免印花税，`BacktestConfig.etf_stamp_exempt=True` 已处理；仍计佣金（万2.5，最低5元）与过户费（0.001%）。

区间说明：数据实际到 2026-12-09（当前最新交易日），因此 2026-12-10 至 12-31 无数据，报告中的结束日期以实际数据为准。

## 均线回归策略与实盘模拟看板

`MeanReversionStrategy`：20日均线偏离 z-score，z ≤ -1.5 买入，回归均线（z ≥ 0）或持有 20 根 bar 后卖出，冷却 5 根 bar。所有信号只用当前 bar 之前的数据，成交在下一根 bar 开盘。

实盘模拟看板同时运行基准策略和均线回归策略，输出 KPI 卡片、持仓、止损记录、交易记录、净值历史，以及每个策略一张 TC1 风格四面板图（净值/回撤/仓位/日收益）：

```powershell
python -m code.run_paper_trading
```

产物目录：`simulationData/均线回归测试/live/`
- `live_dashboard.html`
- `tc1_live_baseline.png`、`tc1_live_mean_reversion.png`

本次结果（2023-06-01 ~ 2026-12-09）：

| 策略 | 累计收益 | 年化 | 最大回撤 | Sharpe | 胜率 | 交易数 |
|---|---|---|---|---|---|---|
| 基准买入持有 | +14.55% | 4.09% | 22.23% | 0.31 | - | 1 |
| 均线回归 | +10.01% | 2.85% | 13.55% | 0.33 | 69.57% | 46 |

均线回归在本次样本中收益低于基准，但回撤明显更小、Sharpe 略高、胜率接近 70%。换手率 45 倍意味着高换手对成本非常敏感，需谨慎看待。

## TC1 / TC2 / TC3 稳健性分析

- TC1：单次完整回测
- TC2：20 个不同起点、相同结束日的回测，观察参数/起点敏感度
- TC3：40 个相同长度（252 交易日）的滚动窗口回测

```powershell
python -m code.run_robustness
```

产物目录：`testData/均线回归测试/robustness/{baseline,mean_reversion}/`
- `robustness_report.html`
- `tc1.png`、`tc2.png`、`tc3.png`

本次结果：

| 策略 | TC1 | TC2 平均 | TC3 平均 |
|---|---|---|---|
| 基准买入持有 | +14.55% | +13.74% | +5.86% |
| 均线回归 | +10.01% | +4.53% | +2.58% |

基准策略在不同起点下更稳定；均线回归的 TC3 平均收益为正但幅度有限，说明当前参数下的优势主要来自回撤控制而非绝对收益。

图表中的文字标签使用英文，避免不同系统缺少中文字体导致乱码。
