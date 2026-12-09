"""Configuration objects. Everything that affects a backtest result lives here."""

from __future__ import annotations

from dataclasses import asdict, dataclass, fields
from typing import Any, Mapping


@dataclass
class BacktestConfig:
    start: str
    end: str
    initial_cash: float = 1_000_000.0

    # A-share cost model
    commission_rate: float = 0.00025   # 万2.5
    min_commission: float = 5.0        # 最低5元
    stamp_duty_rate: float = 0.0005    # 卖出印花税 0.05%
    etf_stamp_exempt: bool = True      # ETF 交易免印花税
    transfer_fee_rate: float = 0.00001 # 过户费 0.001%
    slippage_bp: float = 5.0           # 5 basis points

    # Trading rules
    lot_size: int = 100
    fill_at: str = "next_open"         # signals execute on the next bar's open
    benchmark: str = "000300.SH"

    # Paths
    data_dir: str = ""
    output_dir: str = ""

    @classmethod
    def from_dict(cls, values: Mapping[str, Any]) -> "BacktestConfig":
        valid = {f.name for f in fields(cls)}
        return cls(**{k: v for k, v in values.items() if k in valid})

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)
