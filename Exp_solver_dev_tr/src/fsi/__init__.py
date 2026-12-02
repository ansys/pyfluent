"""Compact two-dimensional fluid-structure interaction reference solver."""

from .solver import FSIResult, FSISettings, FSIStep, FSISolver
from .visualization import LiveFSIPlotter, plot_fsi_result

__all__ = [
    "FSIResult",
    "FSISettings",
    "FSIStep",
    "FSISolver",
    "LiveFSIPlotter",
    "plot_fsi_result",
]
