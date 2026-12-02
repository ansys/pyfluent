"""Three-dimensional external-flow finite-volume reference solver."""

from .solver import (
    FiniteWingResult,
    FiniteWingSettings,
    FiniteWingSolver,
    FiniteWingIteration,
    FiniteWingTransientIteration,
    FiniteWingTransientSettings,
)
from .visualization import LiveFiniteWingPlotter, plot_finite_wing_result

__all__ = [
    "FiniteWingResult",
    "FiniteWingSettings",
    "FiniteWingSolver",
    "FiniteWingIteration",
    "FiniteWingTransientIteration",
    "FiniteWingTransientSettings",
    "LiveFiniteWingPlotter",
    "plot_finite_wing_result",
]
