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
