"""Finite-volume solver for steady heat conduction in a rectangular plate."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from math import isfinite
from numbers import Integral, Real

import numpy as np
from numpy.typing import NDArray
from scipy.sparse import coo_matrix, csr_matrix

FloatArray = NDArray[np.float64]


@dataclass(frozen=True, slots=True)
class HeatSettings:
    """Geometry, material, mesh, and boundary data for a 2D plate.

    All values use SI units except temperatures, which are in degrees Celsius.
    A ``None`` boundary temperature is insulated when convection is disabled
    and convective when enabled. At least one edge must define a heat exchange
    condition.
    """

    width: float = 1.0
    height: float = 1.0
    nx: int = 50
    ny: int = 50
    thermal_conductivity: float = 10.0
    left_temperature_c: float | None = 0.0
    right_temperature_c: float | None = 0.0
    bottom_temperature_c: float | None = 0.0
    top_temperature_c: float | None = 100.0
    max_iterations: int = 10000
    residual_tolerance: float = 1e-8
    relaxation_factor: float = 1.7
    convection_enabled: bool = False
    convection_heat_transfer_coefficient_w_m2_k: float | None = None
    ambient_temperature_c: float | None = None

    def __post_init__(self) -> None:
        for name in ("width", "height", "thermal_conductivity"):
            value = getattr(self, name)
            if isinstance(value, bool) or not isinstance(value, Real):
                raise TypeError(f"{name} must be a finite positive number")
            if not isfinite(value) or value <= 0.0:
                raise ValueError(f"{name} must be a finite positive number")
        for name in ("nx", "ny"):
            value = getattr(self, name)
            if isinstance(value, bool) or not isinstance(value, Integral):
                raise TypeError(f"{name} must be an integer")
            if value < 2:
                raise ValueError(f"{name} must be at least 2")
        if (
            isinstance(self.max_iterations, bool)
            or not isinstance(self.max_iterations, Integral)
            or self.max_iterations < 1
        ):
            raise ValueError("max_iterations must be a positive integer")
        if (
            isinstance(self.residual_tolerance, bool)
            or not isinstance(self.residual_tolerance, Real)
            or not isfinite(self.residual_tolerance)
            or self.residual_tolerance <= 0.0
        ):
            raise ValueError("residual_tolerance must be a finite positive number")
        if (
            isinstance(self.relaxation_factor, bool)
            or not isinstance(self.relaxation_factor, Real)
            or not isfinite(self.relaxation_factor)
            or not 0.0 < self.relaxation_factor < 2.0
        ):
            raise ValueError("relaxation_factor must be in (0, 2)")
        for name in (
            "left_temperature_c",
            "right_temperature_c",
            "bottom_temperature_c",
            "top_temperature_c",
        ):
            value = getattr(self, name)
            if value is not None and (
                isinstance(value, bool)
                or not isinstance(value, Real)
                or not isfinite(value)
            ):
                raise ValueError(f"{name} must be a finite number or None")
        if not isinstance(self.convection_enabled, bool):
            raise TypeError("convection_enabled must be a bool")
        no_prescribed_temperatures = all(
            getattr(self, name) is None
            for name in (
                "left_temperature_c",
                "right_temperature_c",
                "bottom_temperature_c",
                "top_temperature_c",
            )
        )
        if self.convection_enabled:
            coefficient = self.convection_heat_transfer_coefficient_w_m2_k
            ambient_temperature = self.ambient_temperature_c
            if (
                isinstance(coefficient, bool)
                or not isinstance(coefficient, Real)
                or not isfinite(coefficient)
                or coefficient <= 0.0
            ):
                raise ValueError(
                    "convection_heat_transfer_coefficient_w_m2_k must be a "
                    "finite positive number when convection is enabled"
                )
            if (
                isinstance(ambient_temperature, bool)
                or not isinstance(ambient_temperature, Real)
                or not isfinite(ambient_temperature)
            ):
                raise ValueError(
                    "ambient_temperature_c must be finite when convection is enabled"
                )
            if not no_prescribed_temperatures and all(
                getattr(self, name) is not None
                for name in (
                    "left_temperature_c",
                    "right_temperature_c",
                    "bottom_temperature_c",
                    "top_temperature_c",
                )
            ):
                raise ValueError(
                    "convection_enabled requires at least one edge without a "
                    "prescribed temperature"
                )
        elif no_prescribed_temperatures:
            raise ValueError("at least one edge must have a prescribed temperature")


@dataclass(frozen=True, slots=True)
class HeatResult:
    """Cell-centered temperature, heat flux, and iterative solve status."""

    temperature_c: FloatArray
    heat_flux_x: FloatArray
    heat_flux_y: FloatArray
    x_centers: FloatArray
    y_centers: FloatArray
    settings: HeatSettings
    iterations: int
    relative_residual: float
    converged: bool


@dataclass(frozen=True, slots=True)
class HeatIteration:
    """Convergence diagnostic for one steady-solver iteration."""

    iteration: int
    relative_residual: float


HeatIterationObserver = Callable[[HeatIteration, HeatResult], None]


class HeatSolver:
    """Iteratively solve steady conduction with fixed and optional convective edges.

    The governing equation is ``div(k grad(T)) = 0`` for constant thermal
    conductivity ``k``. Convection is a Robin boundary condition applied to
    edges whose temperature is ``None``. The matrix is assembled with face
    conductances and solved by successive over-relaxation.
    """

    def __init__(self, settings: HeatSettings = HeatSettings()) -> None:
        if not isinstance(settings, HeatSettings):
            raise TypeError("settings must be a HeatSettings instance")
        self.settings = settings

    def _assemble_system(self) -> tuple[csr_matrix, FloatArray]:
        settings = self.settings
        nx = settings.nx
        ny = settings.ny
        dx = settings.width / nx
        dy = settings.height / ny
        conductivity = settings.thermal_conductivity
        x_conductance = conductivity * dy / dx
        y_conductance = conductivity * dx / dy
        convection_coefficient = settings.convection_heat_transfer_coefficient_w_m2_k
        ambient_temperature = settings.ambient_temperature_c
        if settings.convection_enabled and (
            convection_coefficient is None or ambient_temperature is None
        ):
            raise RuntimeError("enabled convection is missing validated inputs")
        matrix_rows: list[int] = []
        matrix_columns: list[int] = []
        matrix_values: list[float] = []
        rhs = np.zeros(nx * ny, dtype=np.float64)

        boundaries = (
            ("left_temperature_c", 0, -1, x_conductance, dy, 0.5 * dx),
            ("right_temperature_c", 0, 1, x_conductance, dy, 0.5 * dx),
            ("bottom_temperature_c", -1, 0, y_conductance, dx, 0.5 * dy),
            ("top_temperature_c", 1, 0, y_conductance, dx, 0.5 * dy),
        )
        for row in range(ny):
            for column in range(nx):
                cell = row * nx + column
                diagonal = 0.0
                for (
                    boundary_name,
                    row_offset,
                    column_offset,
                    conductance,
                    face_area,
                    half_cell_distance,
                ) in boundaries:
                    neighbor_row = row + row_offset
                    neighbor_column = column + column_offset
                    has_neighbor = (
                        0 <= neighbor_row < ny and 0 <= neighbor_column < nx
                    )
                    if has_neighbor:
                        diagonal += conductance
                        matrix_rows.append(cell)
                        matrix_columns.append(neighbor_row * nx + neighbor_column)
                        matrix_values.append(-conductance)
                    else:
                        boundary_temperature = getattr(settings, boundary_name)
                        if boundary_temperature is not None:
                            boundary_conductance = 2.0 * conductance
                            diagonal += boundary_conductance
                            rhs[cell] += boundary_conductance * boundary_temperature
                        elif settings.convection_enabled:
                            assert convection_coefficient is not None
                            assert ambient_temperature is not None
                            boundary_conductance = face_area / (
                                half_cell_distance / conductivity
                                + 1.0 / convection_coefficient
                            )
                            diagonal += boundary_conductance
                            rhs[cell] += boundary_conductance * ambient_temperature
                matrix_rows.append(cell)
                matrix_columns.append(cell)
                matrix_values.append(diagonal)

        matrix = coo_matrix(
            (matrix_values, (matrix_rows, matrix_columns)),
            shape=(nx * ny, nx * ny),
        ).tocsr()
        return matrix, rhs

    def _make_result(
        self,
        temperature: FloatArray,
        *,
        iterations: int,
        relative_residual: float,
        converged: bool,
    ) -> HeatResult:
        settings = self.settings
        nx = settings.nx
        ny = settings.ny
        dx = settings.width / settings.nx
        dy = settings.height / settings.ny
        temperature_gradient_y, temperature_gradient_x = np.gradient(
            temperature, dy, dx
        )
        x_centers = (np.arange(nx, dtype=np.float64) + 0.5) * dx
        y_centers = (np.arange(ny, dtype=np.float64) + 0.5) * dy
        return HeatResult(
            temperature_c=temperature.copy(),
            heat_flux_x=-settings.thermal_conductivity * temperature_gradient_x,
            heat_flux_y=-settings.thermal_conductivity * temperature_gradient_y,
            x_centers=x_centers,
            y_centers=y_centers,
            settings=settings,
            iterations=iterations,
            relative_residual=relative_residual,
            converged=converged,
        )

    def run(
        self, observer: HeatIterationObserver | None = None
    ) -> HeatResult:
        """Solve iteratively, notifying an optional observer after each sweep."""
        if observer is not None and not callable(observer):
            raise TypeError("observer must be callable")

        settings = self.settings
        matrix, rhs = self._assemble_system()
        nx = settings.nx
        ny = settings.ny
        prescribed_temperatures = [
            value
            for value in (
                settings.left_temperature_c,
                settings.right_temperature_c,
                settings.bottom_temperature_c,
                settings.top_temperature_c,
            )
            if value is not None
        ]
        initial_temperature = (
            float(np.mean(prescribed_temperatures))
            if prescribed_temperatures
            else float(settings.ambient_temperature_c)
        )
        temperature = np.full(
            nx * ny, initial_temperature, dtype=np.float64
        )
        diagonal = matrix.diagonal()
        indptr = matrix.indptr
        indices = matrix.indices
        coefficients = matrix.data
        rhs_scale = max(1.0, float(np.max(np.abs(rhs))))
        relative_residual = float("inf")
        converged = False
        iteration = 0

        for iteration in range(1, settings.max_iterations + 1):
            for cell in range(nx * ny):
                off_diagonal_sum = 0.0
                for position in range(indptr[cell], indptr[cell + 1]):
                    neighbor = indices[position]
                    if neighbor != cell:
                        off_diagonal_sum += coefficients[position] * temperature[neighbor]
                gauss_seidel_value = (rhs[cell] - off_diagonal_sum) / diagonal[cell]
                temperature[cell] += settings.relaxation_factor * (
                    gauss_seidel_value - temperature[cell]
                )

            residual = matrix @ temperature - rhs
            relative_residual = float(np.max(np.abs(residual)) / rhs_scale)
            converged = relative_residual <= settings.residual_tolerance
            if observer is not None:
                temperature_field = temperature.reshape((ny, nx)).copy()
                observer(
                    HeatIteration(iteration, relative_residual),
                    self._make_result(
                        temperature_field,
                        iterations=iteration,
                        relative_residual=relative_residual,
                        converged=converged,
                    ),
                )
            if converged:
                break

        temperature_field = temperature.reshape((ny, nx))
        if not np.all(np.isfinite(temperature_field)):
            raise RuntimeError("heat-conduction solve produced non-finite temperatures")
        return self._make_result(
            temperature_field,
            iterations=iteration,
            relative_residual=relative_residual,
            converged=converged,
        )
