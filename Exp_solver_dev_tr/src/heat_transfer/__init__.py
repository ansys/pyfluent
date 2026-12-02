"""Basic steady two-dimensional heat conduction on a rectangular plate."""

from .solver import HeatIteration, HeatResult, HeatSettings, HeatSolver
from .visualization import LiveHeatPlotter, plot_heat_result

__all__ = [
    "HeatIteration",
    "HeatResult",
    "HeatSettings",
    "HeatSolver",
    "LiveHeatPlotter",
    "plot_heat_result",
]
