"""Example strategies for demonstration and testing."""

from .baseline import BaselineBuyHoldStrategy
from .dual_ma import DualMaStrategy
from .mean_reversion import MeanReversionStrategy

__all__ = ["BaselineBuyHoldStrategy", "DualMaStrategy", "MeanReversionStrategy"]
