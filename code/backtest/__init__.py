"""Event-driven backtesting engine with A-share trading rules."""

from .engine import Engine
from .metrics import compute_metrics

__all__ = ["Engine", "compute_metrics"]
