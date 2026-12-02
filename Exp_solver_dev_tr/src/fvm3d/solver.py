"""Steady 3D incompressible flow around a finite rectangular wing."""

from __future__ import annotations

from dataclasses import dataclass
from math import cos, isfinite, pi, sin
from numbers import Integral, Real
from typing import Callable

import numpy as np
from numpy.typing import NDArray
from scipy.sparse import coo_matrix, csr_matrix
from scipy.sparse.linalg import LinearOperator, cg

FloatArray = NDArray[np.float64]
BoolArray = NDArray[np.bool_]
IndexArray = NDArray[np.int64]


@dataclass(frozen=True, slots=True)
class FiniteWingSettings:
    """Fluid, grid, wing, and iteration controls; dimensional values are SI.

    The wing chord is aligned with x, its span with z, and its normal with y.
    Positive angle of attack is represented in the wing-fixed frame by a
    negative y component of the incoming flow. Exactly one of ``inlet_speed``,
    ``inlet_velocity_x``, and ``inlet_velocity_y`` must be supplied.

    The solver uses pseudo-time steps internally to march toward a steady
    solution. ``max_iterations`` controls the number of such iterations; no
    physical-time horizon is modeled.
    """

    length_x: float = 6.0
    length_y: float = 3.0
    length_z: float = 3.0
    nx: int = 48
    ny: int = 25
    nz: int = 25
    density: float = 1.0
    dynamic_viscosity: float = 0.001
    wing_leading_edge_x: float = 1.5
    wing_chord: float = 1.0
    wing_span: float = 1.5
    wing_thickness: float = 0.12
    angle_of_attack_degrees: float = 5.0
    inlet_speed: float | None = 1.0
    inlet_velocity_x: float | None = None
    inlet_velocity_y: float | None = None
    pseudo_time_step_cap: float = 0.005
    minimum_pseudo_time_step: float = 1e-8
    max_iterations: int = 200
    cfl_limit: float = 0.25
    pressure_tolerance: float = 1e-8
    max_pressure_iterations: int = 1000

    def __post_init__(self) -> None:
        for name in (
            "length_x",
            "length_y",
            "length_z",
            "density",
            "dynamic_viscosity",
            "wing_chord",
            "wing_span",
            "wing_thickness",
            "pseudo_time_step_cap",
            "minimum_pseudo_time_step",
            "pressure_tolerance",
        ):
            value = getattr(self, name)
            if isinstance(value, bool) or not isinstance(value, Real):
                raise TypeError(f"{name} must be a finite positive number")
            if not isfinite(value) or value <= 0.0:
                raise ValueError(f"{name} must be a finite positive number")
        for name in ("nx", "ny", "nz"):
            value = getattr(self, name)
            if isinstance(value, bool) or not isinstance(value, Integral):
                raise TypeError(f"{name} must be an integer")
            if value < 4:
                raise ValueError(f"{name} must be at least 4")
        for name in ("wing_leading_edge_x", "angle_of_attack_degrees"):
            value = getattr(self, name)
            if isinstance(value, bool) or not isinstance(value, Real):
                raise TypeError(f"{name} must be a finite number")
            if not isfinite(value):
                raise ValueError(f"{name} must be a finite number")
        if not -5.0 <= self.angle_of_attack_degrees <= 20.0:
            raise ValueError("angle_of_attack_degrees must be between -5 and 20")
        for name in ("inlet_speed", "inlet_velocity_x", "inlet_velocity_y"):
            value = getattr(self, name)
            if value is not None and (
                isinstance(value, bool)
                or not isinstance(value, Real)
                or not isfinite(value)
            ):
                raise ValueError(f"{name} must be a finite number or None")
        if sum(
            value is not None
            for value in (self.inlet_speed, self.inlet_velocity_x, self.inlet_velocity_y)
        ) != 1:
            raise ValueError(
                "specify exactly one of inlet_speed, inlet_velocity_x, "
                "or inlet_velocity_y"
            )
        if self.inlet_speed is not None and self.inlet_speed <= 0.0:
            raise ValueError("inlet_speed must be positive")
        if self.inlet_velocity_x is not None and self.inlet_velocity_x <= 0.0:
            raise ValueError("inlet_velocity_x must be positive")
        alpha = self.angle_of_attack_degrees * pi / 180.0
        if self.inlet_velocity_y is not None:
            if abs(sin(alpha)) <= 1e-12:
                raise ValueError(
                    "inlet_velocity_y cannot determine speed at zero angle of attack"
                )
            if -self.inlet_velocity_y / sin(alpha) <= 0.0:
                raise ValueError(
                    "inlet_velocity_y sign must match the configured angle of attack"
                )
        if (
            isinstance(self.max_iterations, bool)
            or not isinstance(self.max_iterations, Integral)
            or self.max_iterations < 1
        ):
            raise ValueError("max_iterations must be a positive integer")
        if self.minimum_pseudo_time_step > self.pseudo_time_step_cap:
            raise ValueError(
                "minimum_pseudo_time_step must not exceed pseudo_time_step_cap"
            )
        if (
            isinstance(self.cfl_limit, bool)
            or not isinstance(self.cfl_limit, Real)
            or not isfinite(self.cfl_limit)
            or not 0.0 < self.cfl_limit <= 1.0
        ):
            raise ValueError("cfl_limit must be in (0, 1]")
        if (
            isinstance(self.max_pressure_iterations, bool)
            or not isinstance(self.max_pressure_iterations, Integral)
            or self.max_pressure_iterations < 1
        ):
            raise ValueError("max_pressure_iterations must be a positive integer")
        if (
            self.wing_leading_edge_x < 0.0
            or self.wing_leading_edge_x + self.wing_chord >= self.length_x
        ):
            raise ValueError("the wing chord must lie inside the x domain")
        if self.wing_span >= self.length_z or self.wing_thickness >= self.length_y:
            raise ValueError("the wing must fit inside the y-z domain")

    @property
    def inlet_velocity(self) -> tuple[float, float, float]:
        """Return the resolved ``(u, v, w)`` freestream velocity."""
        alpha = self.angle_of_attack_degrees * pi / 180.0
        cosine = cos(alpha)
        sine = sin(alpha)
        if self.inlet_speed is not None:
            speed = float(self.inlet_speed)
        elif self.inlet_velocity_x is not None:
            speed = float(self.inlet_velocity_x) / cosine
        else:
            assert self.inlet_velocity_y is not None
            speed = -float(self.inlet_velocity_y) / sine
        return speed * cosine, -speed * sine, 0.0

    @property
    def reynolds_number(self) -> float:
        """Return the chord-based Reynolds number for the resolved freestream."""
        speed = float(np.hypot(*self.inlet_velocity[:2]))
        return self.density * speed * self.wing_chord / self.dynamic_viscosity


@dataclass(frozen=True, slots=True)
class FiniteWingIteration:
    """Steady pseudo-time diagnostics after one projected iteration."""

    iteration: int
    pseudo_time_step: float
    max_speed: float
    max_divergence: float
    cfl_number: float
    pressure_residual: float


@dataclass(frozen=True, slots=True)
class FiniteWingTransientSettings:
    """Physical-time controls and angle-of-attack schedule for a transient run.

    Schedule entries are ``(time_seconds, angle_degrees)`` pairs. Values
    between entries are linearly interpolated, and the final angle is held
    after the last entry.
    """

    end_time: float
    angle_of_attack_schedule: tuple[tuple[float, float], ...]
    time_step_cap: float = 0.01
    minimum_time_step: float = 1e-8
    outlet_sponge_length: float = 2.0

    def __post_init__(self) -> None:
        for name in (
            "end_time",
            "time_step_cap",
            "minimum_time_step",
            "outlet_sponge_length",
        ):
            value = getattr(self, name)
            if isinstance(value, bool) or not isinstance(value, Real):
                raise TypeError(f"{name} must be a finite positive number")
            if not isfinite(value) or value <= 0.0:
                raise ValueError(f"{name} must be a finite positive number")
        if self.minimum_time_step > self.time_step_cap:
            raise ValueError("minimum_time_step must not exceed time_step_cap")

        schedule = self.angle_of_attack_schedule
        if not isinstance(schedule, (list, tuple)) or len(schedule) < 2:
            raise ValueError("angle_of_attack_schedule must contain at least two points")
        normalized_schedule: list[tuple[float, float]] = []
        for index, point in enumerate(schedule):
            if not isinstance(point, (list, tuple)) or len(point) != 2:
                raise TypeError(
                    "each angle-of-attack schedule entry must be a time/angle pair"
                )
            point_time, angle = point
            for name, value in (("schedule time", point_time), ("angle", angle)):
                if isinstance(value, bool) or not isinstance(value, Real):
                    raise TypeError(f"{name} must be a finite number")
                if not isfinite(value):
                    raise ValueError(f"{name} must be a finite number")
            if point_time < 0.0:
                raise ValueError("schedule times must be non-negative")
            if not -5.0 <= angle <= 20.0:
                raise ValueError("schedule angles must be between -5 and 20 degrees")
            if index == 0 and point_time != 0.0:
                raise ValueError("the angle-of-attack schedule must start at time 0")
            if normalized_schedule and point_time <= normalized_schedule[-1][0]:
                raise ValueError("schedule times must be strictly increasing")
            normalized_schedule.append((float(point_time), float(angle)))
        if normalized_schedule[-1][0] < self.end_time:
            raise ValueError(
                "the angle-of-attack schedule must cover the configured end_time"
            )
        object.__setattr__(self, "angle_of_attack_schedule", tuple(normalized_schedule))

    def angle_of_attack_at(self, time: float) -> float:
        """Return the linearly interpolated angle at physical ``time``."""
        times = [point[0] for point in self.angle_of_attack_schedule]
        angles = [point[1] for point in self.angle_of_attack_schedule]
        return float(np.interp(time, times, angles))


@dataclass(frozen=True, slots=True)
class FiniteWingTransientIteration:
    """Physical-time diagnostics after one transient flow step."""

    iteration: int
    time: float
    time_step: float
    angle_of_attack_degrees: float
    max_speed: float
    max_divergence: float
    cfl_number: float
    pressure_residual: float


@dataclass(frozen=True, slots=True)
class FiniteWingResult:
    """Cell-centered velocity/pressure fields and the finite-wing geometry."""

    velocity_x: FloatArray
    velocity_y: FloatArray
    velocity_z: FloatArray
    pressure: FloatArray
    solid_mask: BoolArray
    x_centers: FloatArray
    y_centers: FloatArray
    z_centers: FloatArray
    history: tuple[FiniteWingIteration | FiniteWingTransientIteration, ...]
    settings: FiniteWingSettings
    physical_time: float | None = None
    angle_of_attack_degrees: float | None = None

    @property
    def iterations(self) -> int:
        return len(self.history)


IterationObserver = Callable[
    [FiniteWingIteration | FiniteWingTransientIteration, FiniteWingResult], None
]


def _assemble_pressure_matrix(
    solid: BoolArray,
    dx: float,
    dy: float,
    dz: float,
    *,
    outlet_dirichlet: bool = True,
) -> tuple[csr_matrix, IndexArray]:
    """Build the pressure-correction operator over fluid cells only."""
    ny, nx, nz = solid.shape
    indices = np.full(solid.shape, -1, dtype=np.int64)
    indices[~solid] = np.arange(np.count_nonzero(~solid), dtype=np.int64)
    coefficients_by_axis = (1.0 / dy**2, 1.0 / dx**2, 1.0 / dz**2)
    directions = (
        (-1, 0, 0, coefficients_by_axis[0], False),
        (1, 0, 0, coefficients_by_axis[0], False),
        (0, -1, 0, coefficients_by_axis[1], False),
        (0, 1, 0, coefficients_by_axis[1], True),
        (0, 0, -1, coefficients_by_axis[2], False),
        (0, 0, 1, coefficients_by_axis[2], False),
    )
    rows: list[int] = []
    columns: list[int] = []
    values: list[float] = []
    for row in range(ny):
        for column in range(nx):
            for depth in range(nz):
                cell_index = int(indices[row, column, depth])
                if cell_index < 0:
                    continue
                diagonal = 0.0
                for row_offset, column_offset, depth_offset, weight, outlet in directions:
                    next_row = row + row_offset
                    next_column = column + column_offset
                    next_depth = depth + depth_offset
                    if (
                        0 <= next_row < ny
                        and 0 <= next_column < nx
                        and 0 <= next_depth < nz
                    ):
                        neighbor_index = int(indices[next_row, next_column, next_depth])
                        if neighbor_index >= 0:
                            diagonal += weight
                            rows.append(cell_index)
                            columns.append(neighbor_index)
                            values.append(-weight)
                    elif outlet and outlet_dirichlet:
                        diagonal += 2.0 * weight
                rows.append(cell_index)
                columns.append(cell_index)
                values.append(diagonal)
    matrix = coo_matrix(
        (values, (rows, columns)),
        shape=(int(np.count_nonzero(~solid)), int(np.count_nonzero(~solid))),
    ).tocsr()
    return matrix, indices


class FiniteWingSolver:
    """Iterate low-Re incompressible flow toward a steady finite-wing solution.

    Velocities are stored on MAC faces and pressure at cell centers. Momentum
    uses explicit upwind advection and diffusion with internal pseudo-time
    stepping; pressure is projected with a sparse conjugate-gradient solve.
    The wing is a grid-aligned rectangular solid, so this reference solver is
    intended for qualitative visualization, not validated aerodynamic
    coefficients.
    """

    def __init__(self, settings: FiniteWingSettings = FiniteWingSettings()) -> None:
        if not isinstance(settings, FiniteWingSettings):
            raise TypeError("settings must be a FiniteWingSettings instance")
        self.settings = settings
        self.dx = settings.length_x / settings.nx
        self.dy = settings.length_y / settings.ny
        self.dz = settings.length_z / settings.nz
        self.x_centers = (np.arange(settings.nx, dtype=np.float64) + 0.5) * self.dx
        self.y_centers = (np.arange(settings.ny, dtype=np.float64) + 0.5) * self.dy
        self.z_centers = (np.arange(settings.nz, dtype=np.float64) + 0.5) * self.dz
        self._solid = self._make_wing_mask()
        self._u_blocked = np.zeros(
            (settings.ny, settings.nx + 1, settings.nz), dtype=np.bool_
        )
        self._v_blocked = np.zeros(
            (settings.ny + 1, settings.nx, settings.nz), dtype=np.bool_
        )
        self._w_blocked = np.zeros(
            (settings.ny, settings.nx, settings.nz + 1), dtype=np.bool_
        )
        self._u_blocked[:, 1:-1, :] = self._solid[:, :-1, :] | self._solid[:, 1:, :]
        self._v_blocked[1:-1, :, :] = self._solid[:-1, :, :] | self._solid[1:, :, :]
        self._w_blocked[:, :, 1:-1] = self._solid[:, :, :-1] | self._solid[:, :, 1:]
        self._pressure_matrix, self._pressure_indices = _assemble_pressure_matrix(
            self._solid, self.dx, self.dy, self.dz
        )
        self._pressure_diagonal = self._pressure_matrix.diagonal()
        neumann_matrix, _ = _assemble_pressure_matrix(
            self._solid,
            self.dx,
            self.dy,
            self.dz,
            outlet_dirichlet=False,
        )
        reference_index = 0
        active_pressure_indices = np.ones(
            neumann_matrix.shape[0], dtype=np.bool_
        )
        active_pressure_indices[reference_index] = False
        self._neumann_active_pressure_indices = active_pressure_indices
        self._neumann_pressure_matrix = neumann_matrix[
            active_pressure_indices
        ][:, active_pressure_indices].tocsr()
        self._neumann_pressure_diagonal = self._neumann_pressure_matrix.diagonal()

    def _make_wing_mask(self) -> BoolArray:
        settings = self.settings
        x_inside = (
            (self.x_centers >= settings.wing_leading_edge_x)
            & (self.x_centers < settings.wing_leading_edge_x + settings.wing_chord)
        )
        y_center = 0.5 * settings.length_y
        z_center = 0.5 * settings.length_z
        y_inside = np.abs(self.y_centers - y_center) <= 0.5 * max(
            settings.wing_thickness, self.dy
        )
        z_inside = np.abs(self.z_centers - z_center) <= 0.5 * settings.wing_span
        solid = y_inside[:, None, None] & x_inside[None, :, None] & z_inside[None, None, :]
        if not np.any(solid):
            raise ValueError("the wing geometry does not cover any mesh cells")
        if np.all(solid):
            raise ValueError("the wing geometry cannot occupy the whole flow domain")
        return solid

    def _apply_face_boundaries(
        self,
        u: FloatArray,
        v: FloatArray,
        w: FloatArray,
        *,
        inlet_velocity: tuple[float, float, float] | None = None,
        set_farfield_tangential_values: bool = True,
    ) -> None:
        if inlet_velocity is None:
            inlet_velocity = self.settings.inlet_velocity
        inlet_x, inlet_y, _ = inlet_velocity
        u[:, 0, :] = inlet_x
        v[0, :, :] = inlet_y
        v[-1, :, :] = inlet_y
        w[:, :, 0] = 0.0
        w[:, :, -1] = 0.0
        if set_farfield_tangential_values:
            u[:, -1, :] = u[:, -2, :]
            v[:, 0, :] = inlet_y
            v[:, -1, :] = v[:, -2, :]
            w[:, 0, :] = 0.0
            w[:, -1, :] = w[:, -2, :]
            u[0, :, :] = inlet_x
            u[-1, :, :] = inlet_x
            u[:, :, 0] = inlet_x
            u[:, :, -1] = inlet_x
            v[:, :, 0] = inlet_y
            v[:, :, -1] = inlet_y
            w[0, :, :] = 0.0
            w[-1, :, :] = 0.0
        u[self._u_blocked] = 0.0
        v[self._v_blocked] = 0.0
        w[self._w_blocked] = 0.0

    def _initial_velocity(
        self, inlet_velocity: tuple[float, float, float] | None = None
    ) -> tuple[FloatArray, FloatArray, FloatArray]:
        settings = self.settings
        if inlet_velocity is None:
            inlet_velocity = settings.inlet_velocity
        inlet_x, inlet_y, inlet_z = inlet_velocity
        u = np.full(
            (settings.ny, settings.nx + 1, settings.nz), inlet_x, dtype=np.float64
        )
        v = np.full(
            (settings.ny + 1, settings.nx, settings.nz), inlet_y, dtype=np.float64
        )
        w = np.full(
            (settings.ny, settings.nx, settings.nz + 1), inlet_z, dtype=np.float64
        )
        self._apply_face_boundaries(u, v, w, inlet_velocity=inlet_velocity)
        return u, v, w

    @staticmethod
    def _cell_velocity(
        u: FloatArray, v: FloatArray, w: FloatArray
    ) -> tuple[FloatArray, FloatArray, FloatArray]:
        return (
            0.5 * (u[:, :-1, :] + u[:, 1:, :]),
            0.5 * (v[:-1, :, :] + v[1:, :, :]),
            0.5 * (w[:, :, :-1] + w[:, :, 1:]),
        )

    def _velocity_neighbor(
        self,
        field: FloatArray,
        axis: int,
        direction: int,
        solid: BoolArray,
        farfield_value: float,
        advector: FloatArray,
    ) -> FloatArray:
        shifted_field = np.roll(field, shift=-direction, axis=axis)
        shifted_solid = np.roll(solid, shift=-direction, axis=axis)
        neighbor = np.where(shifted_solid, -field, shifted_field)
        if axis == 1 and direction < 0:
            boundary = 2.0 * farfield_value - field[:, 0, :]
            neighbor[:, 0, :] = boundary
        elif axis == 1 and direction > 0:
            backflow = advector[:, -1, :] < 0.0
            neighbor[:, -1, :] = np.where(
                backflow,
                2.0 * farfield_value - field[:, -1, :],
                field[:, -1, :],
            )
        else:
            index = [slice(None)] * 3
            index[axis] = 0 if direction < 0 else -1
            neighbor[tuple(index)] = (
                2.0 * farfield_value - field[tuple(index)]
            )
        return neighbor

    def _pressure_gradient(
        self,
        pressure: FloatArray,
        axis: int,
        spacing: float,
        *,
        outlet_neumann: bool = False,
    ) -> FloatArray:
        previous = np.roll(pressure, shift=1, axis=axis)
        following = np.roll(pressure, shift=-1, axis=axis)
        previous_solid = np.roll(self._solid, shift=1, axis=axis)
        following_solid = np.roll(self._solid, shift=-1, axis=axis)
        previous = np.where(previous_solid, pressure, previous)
        following = np.where(following_solid, pressure, following)
        if axis == 1:
            previous[:, 0, :] = pressure[:, 0, :]
            following[:, -1, :] = (
                pressure[:, -1, :]
                if outlet_neumann
                else -pressure[:, -1, :]
            )
        else:
            index_low = [slice(None)] * 3
            index_high = [slice(None)] * 3
            index_low[axis] = 0
            index_high[axis] = -1
            previous[tuple(index_low)] = pressure[tuple(index_low)]
            following[tuple(index_high)] = pressure[tuple(index_high)]
        gradient = (following - previous) / (2.0 * spacing)
        gradient[self._solid] = 0.0
        return gradient

    def _predict_velocity(
        self,
        u: FloatArray,
        v: FloatArray,
        w: FloatArray,
        pressure: FloatArray,
        dt: float,
        inlet_velocity: tuple[float, float, float] | None = None,
        *,
        outlet_neumann: bool = False,
    ) -> tuple[FloatArray, FloatArray, FloatArray]:
        settings = self.settings
        if inlet_velocity is None:
            inlet_velocity = settings.inlet_velocity
        inlet_x, inlet_y, inlet_z = inlet_velocity
        cell_u, cell_v, cell_w = self._cell_velocity(u, v, w)
        cell_u[self._solid] = 0.0
        cell_v[self._solid] = 0.0
        cell_w[self._solid] = 0.0
        component_fields = (cell_u, cell_v, cell_w)
        inlet_components = (inlet_x, inlet_y, inlet_z)
        axis_advectors = (cell_v, cell_u, cell_w)
        spacings = (self.dy, self.dx, self.dz)
        momentum_gradient_axes = (1, 0, 2)
        momentum_component_spacings = (self.dx, self.dy, self.dz)
        predicted_components: list[FloatArray] = []
        viscosity = settings.dynamic_viscosity / settings.density

        for component, field in enumerate(component_fields):
            convection = np.zeros_like(field)
            diffusion = np.zeros_like(field)
            for axis, (spacing, advector) in enumerate(
                zip(spacings, axis_advectors)
            ):
                negative = self._velocity_neighbor(
                    field,
                    axis,
                    -1,
                    self._solid,
                    inlet_components[component],
                    advector,
                )
                positive = self._velocity_neighbor(
                    field,
                    axis,
                    1,
                    self._solid,
                    inlet_components[component],
                    advector,
                )
                derivative = np.where(
                    advector >= 0.0,
                    (field - negative) / spacing,
                    (positive - field) / spacing,
                )
                convection += advector * derivative
                diffusion += (negative - 2.0 * field + positive) / spacing**2
            pressure_gradient = self._pressure_gradient(
                pressure,
                momentum_gradient_axes[component],
                momentum_component_spacings[component],
                outlet_neumann=outlet_neumann,
            )
            predicted = field + dt * (
                -convection
                + viscosity * diffusion
                - pressure_gradient / settings.density
            )
            predicted[self._solid] = 0.0
            predicted_components.append(predicted)

        cell_u_star, cell_v_star, cell_w_star = predicted_components
        u_star = np.empty_like(u)
        v_star = np.empty_like(v)
        w_star = np.empty_like(w)
        u_star[:, 1:-1, :] = 0.5 * (cell_u_star[:, :-1, :] + cell_u_star[:, 1:, :])
        v_star[1:-1, :, :] = 0.5 * (cell_v_star[:-1, :, :] + cell_v_star[1:, :, :])
        w_star[:, :, 1:-1] = 0.5 * (cell_w_star[:, :, :-1] + cell_w_star[:, :, 1:])
        u_star[:, 0, :] = inlet_x
        u_star[:, -1, :] = u_star[:, -2, :]
        v_star[0, :, :] = inlet_y
        v_star[-1, :, :] = inlet_y
        w_star[:, :, 0] = inlet_z
        w_star[:, :, -1] = inlet_z
        self._apply_face_boundaries(
            u_star, v_star, w_star, inlet_velocity=inlet_velocity
        )
        return u_star, v_star, w_star

    def _solve_pressure_correction(
        self,
        divergence: FloatArray,
        dt: float,
        *,
        outlet_neumann: bool = False,
    ) -> tuple[FloatArray, float]:
        rhs_full = (
            -self.settings.density / dt * divergence
        )
        rhs = rhs_full[~self._solid]
        if outlet_neumann:
            rhs_sum = float(np.sum(rhs))
            rhs_scale = max(1.0, float(np.sum(np.abs(rhs))))
            if abs(rhs_sum) > 1e-8 * rhs_scale:
                raise RuntimeError(
                    "pressure correction with a fixed-velocity outlet requires "
                    "compatible net boundary flux"
                )
            matrix = self._neumann_pressure_matrix
            diagonal = self._neumann_pressure_diagonal
            active = self._neumann_active_pressure_indices
            solved_values, info = cg(
                matrix,
                rhs[active],
                M=LinearOperator(
                    matrix.shape,
                    matvec=lambda values: values / diagonal,
                    dtype=np.float64,
                ),
                rtol=self.settings.pressure_tolerance,
                atol=0.0,
                maxiter=self.settings.max_pressure_iterations,
            )
            if info != 0:
                raise RuntimeError(
                    "pressure-correction solver failed to converge "
                    f"(status {info})"
                )
            correction_values = np.zeros_like(rhs)
            correction_values[active] = solved_values
            residual = self._neumann_pressure_matrix @ correction_values[active] - rhs[
                active
            ]
        else:
            matrix = self._pressure_matrix
            diagonal = self._pressure_diagonal
            preconditioner = LinearOperator(
                matrix.shape,
                matvec=lambda values: values / diagonal,
                dtype=np.float64,
            )
            correction_values, info = cg(
                matrix,
                rhs,
                M=preconditioner,
                rtol=self.settings.pressure_tolerance,
                atol=0.0,
                maxiter=self.settings.max_pressure_iterations,
            )
            if info != 0:
                raise RuntimeError(
                    "pressure-correction solver failed to converge "
                    f"(status {info})"
                )
            residual = matrix @ correction_values - rhs
        residual_scale = max(1.0, float(np.max(np.abs(rhs))))
        relative_residual = float(np.max(np.abs(residual)) / residual_scale)
        correction = np.zeros_like(divergence)
        correction[~self._solid] = correction_values
        return correction, relative_residual

    def _project(
        self,
        u_star: FloatArray,
        v_star: FloatArray,
        w_star: FloatArray,
        pressure: FloatArray,
        dt: float,
        inlet_velocity: tuple[float, float, float] | None = None,
        *,
        outlet_neumann: bool = False,
    ) -> tuple[FloatArray, FloatArray, FloatArray, FloatArray, FloatArray, float]:
        divergence_before = (
            (u_star[:, 1:, :] - u_star[:, :-1, :]) / self.dx
            + (v_star[1:, :, :] - v_star[:-1, :, :]) / self.dy
            + (w_star[:, :, 1:] - w_star[:, :, :-1]) / self.dz
        )
        divergence_before[self._solid] = 0.0
        correction, pressure_residual = self._solve_pressure_correction(
            divergence_before, dt, outlet_neumann=outlet_neumann
        )
        corrected_u = u_star.copy()
        corrected_v = v_star.copy()
        corrected_w = w_star.copy()
        corrected_u[:, 1:-1, :] -= (
            dt
            / self.settings.density
            * (correction[:, 1:, :] - correction[:, :-1, :])
            / self.dx
        )
        if not outlet_neumann:
            corrected_u[:, -1, :] -= (
                dt
                / self.settings.density
                * (0.0 - correction[:, -1, :])
                / (0.5 * self.dx)
            )
        corrected_v[1:-1, :, :] -= (
            dt
            / self.settings.density
            * (correction[1:, :, :] - correction[:-1, :, :])
            / self.dy
        )
        corrected_w[:, :, 1:-1] -= (
            dt
            / self.settings.density
            * (correction[:, :, 1:] - correction[:, :, :-1])
            / self.dz
        )
        self._apply_face_boundaries(
            corrected_u,
            corrected_v,
            corrected_w,
            inlet_velocity=inlet_velocity,
            set_farfield_tangential_values=False,
        )
        divergence_after = (
            (corrected_u[:, 1:, :] - corrected_u[:, :-1, :]) / self.dx
            + (corrected_v[1:, :, :] - corrected_v[:-1, :, :]) / self.dy
            + (corrected_w[:, :, 1:] - corrected_w[:, :, :-1]) / self.dz
        )
        divergence_after[self._solid] = 0.0
        updated_pressure = pressure + correction
        updated_pressure[self._solid] = 0.0
        return (
            corrected_u,
            corrected_v,
            corrected_w,
            updated_pressure,
            divergence_after,
            pressure_residual,
        )

    def _apply_outlet_sponge(
        self,
        u: FloatArray,
        v: FloatArray,
        w: FloatArray,
        dt: float,
        inlet_velocity: tuple[float, float, float],
        sponge_length: float,
    ) -> None:
        """Damp outgoing disturbances smoothly before the transient outlet."""
        inlet_x, inlet_y, inlet_z = inlet_velocity
        speed = float(np.hypot(inlet_x, inlet_y))
        sponge_start = self.settings.length_x - sponge_length
        face_fraction = np.clip(
            (np.arange(self.settings.nx + 1) * self.dx - sponge_start)
            / sponge_length,
            0.0,
            1.0,
        )
        cell_fraction = np.clip(
            (self.x_centers - sponge_start) / sponge_length,
            0.0,
            1.0,
        )
        damping_rate = 4.0 * speed / sponge_length
        face_decay = np.exp(-damping_rate * dt * face_fraction**2)
        cell_decay = np.exp(-damping_rate * dt * cell_fraction**2)
        u[:] = inlet_x + (u - inlet_x) * face_decay[None, :, None]
        v[:] = inlet_y + (v - inlet_y) * cell_decay[None, :, None]
        w[:] = inlet_z + (w - inlet_z) * cell_decay[None, :, None]

    def _result(
        self,
        u: FloatArray,
        v: FloatArray,
        w: FloatArray,
        pressure: FloatArray,
        history: list[FiniteWingIteration | FiniteWingTransientIteration],
        *,
        physical_time: float | None = None,
        angle_of_attack_degrees: float | None = None,
    ) -> FiniteWingResult:
        velocity_x, velocity_y, velocity_z = self._cell_velocity(u, v, w)
        velocity_x[self._solid] = 0.0
        velocity_y[self._solid] = 0.0
        velocity_z[self._solid] = 0.0
        return FiniteWingResult(
            velocity_x=velocity_x.copy(),
            velocity_y=velocity_y.copy(),
            velocity_z=velocity_z.copy(),
            pressure=pressure.copy(),
            solid_mask=self._solid.copy(),
            x_centers=self.x_centers.copy(),
            y_centers=self.y_centers.copy(),
            z_centers=self.z_centers.copy(),
            history=tuple(history),
            settings=self.settings,
            physical_time=physical_time,
            angle_of_attack_degrees=angle_of_attack_degrees,
        )

    def run(
        self, observer: IterationObserver | None = None
    ) -> FiniteWingResult:
        """Run the configured number of steady pseudo-time iterations.

        If provided, ``observer`` is called after each iteration with its
        diagnostics and a copied snapshot of the current flow fields.
        """
        if observer is not None and not callable(observer):
            raise TypeError("observer must be callable or None")
        settings = self.settings
        u, v, w = self._initial_velocity()
        pressure = np.zeros((settings.ny, settings.nx, settings.nz), dtype=np.float64)
        history: list[FiniteWingIteration] = []
        viscosity = settings.dynamic_viscosity / settings.density
        diffusion_limit = 0.2 / (
            viscosity
            * (1.0 / self.dx**2 + 1.0 / self.dy**2 + 1.0 / self.dz**2)
        )
        for iteration in range(1, settings.max_iterations + 1):
            velocity_x, velocity_y, velocity_z = self._cell_velocity(u, v, w)
            max_x = float(np.max(np.abs(velocity_x[~self._solid])))
            max_y = float(np.max(np.abs(velocity_y[~self._solid])))
            max_z = float(np.max(np.abs(velocity_z[~self._solid])))
            advective_rate = max_x / self.dx + max_y / self.dy + max_z / self.dz
            advective_limit = (
                settings.cfl_limit / advective_rate
                if advective_rate > 0.0
                else settings.pseudo_time_step_cap
            )
            dt = min(
                settings.pseudo_time_step_cap, diffusion_limit, advective_limit
            )
            if dt < settings.minimum_pseudo_time_step:
                raise RuntimeError(
                    f"stable pseudo-time step {dt:.6g} is below "
                    f"minimum_pseudo_time_step "
                    f"{settings.minimum_pseudo_time_step:.6g}"
                )

            u_star, v_star, w_star = self._predict_velocity(u, v, w, pressure, dt)
            (
                u,
                v,
                w,
                pressure,
                divergence_after,
                pressure_residual,
            ) = self._project(u_star, v_star, w_star, pressure, dt)
            velocity_x, velocity_y, velocity_z = self._cell_velocity(u, v, w)
            speed = np.sqrt(velocity_x**2 + velocity_y**2 + velocity_z**2)
            speed[self._solid] = 0.0
            divergence_after[self._solid] = 0.0
            diagnostics = FiniteWingIteration(
                iteration=iteration,
                pseudo_time_step=dt,
                max_speed=float(np.max(speed)),
                max_divergence=float(np.max(np.abs(divergence_after))),
                cfl_number=dt * advective_rate,
                pressure_residual=pressure_residual,
            )
            history.append(diagnostics)
            if observer is not None:
                observer(
                    diagnostics,
                    self._result(u, v, w, pressure, history),
                )

        return self._result(u, v, w, pressure, history)

    def run_transient(
        self,
        transient_settings: FiniteWingTransientSettings,
        observer: IterationObserver | None = None,
    ) -> FiniteWingResult:
        """Advance the flow to physical ``end_time`` with scheduled inlet AoA.

        The inlet speed remains fixed at the magnitude configured in
        ``FiniteWingSettings``. Angle-of-attack values are interpolated from
        the transient schedule at each physical time step.
        """
        if not isinstance(transient_settings, FiniteWingTransientSettings):
            raise TypeError(
                "transient_settings must be a FiniteWingTransientSettings instance"
            )
        if observer is not None and not callable(observer):
            raise TypeError("observer must be callable or None")
        settings = self.settings
        schedule_start_angle = transient_settings.angle_of_attack_schedule[0][1]
        if abs(settings.angle_of_attack_degrees - schedule_start_angle) > 1e-12:
            raise ValueError(
                "settings.angle_of_attack_degrees must match the initial "
                "transient schedule angle"
            )
        if transient_settings.outlet_sponge_length >= settings.length_x:
            raise ValueError("outlet_sponge_length must be shorter than the x domain")
        if (
            settings.length_x - transient_settings.outlet_sponge_length
            <= settings.wing_leading_edge_x + settings.wing_chord
        ):
            raise ValueError("the outlet sponge must begin downstream of the wing")

        speed = float(np.hypot(*settings.inlet_velocity[:2]))

        def inlet_velocity_at(time: float) -> tuple[float, float, float]:
            angle = transient_settings.angle_of_attack_at(time) * pi / 180.0
            return speed * cos(angle), -speed * sin(angle), 0.0

        time = 0.0
        time_tolerance = 1e-12 * max(1.0, transient_settings.end_time)
        current_angle = transient_settings.angle_of_attack_at(time)
        inlet_velocity = inlet_velocity_at(time)
        u, v, w = self._initial_velocity(inlet_velocity)
        pressure = np.zeros((settings.ny, settings.nx, settings.nz), dtype=np.float64)
        history: list[FiniteWingIteration | FiniteWingTransientIteration] = []
        viscosity = settings.dynamic_viscosity / settings.density
        diffusion_limit = 0.2 / (
            viscosity
            * (1.0 / self.dx**2 + 1.0 / self.dy**2 + 1.0 / self.dz**2)
        )

        while time < transient_settings.end_time - time_tolerance:
            velocity_x, velocity_y, velocity_z = self._cell_velocity(u, v, w)
            max_x = float(np.max(np.abs(velocity_x[~self._solid])))
            max_y = float(np.max(np.abs(velocity_y[~self._solid])))
            max_z = float(np.max(np.abs(velocity_z[~self._solid])))
            advective_rate = max_x / self.dx + max_y / self.dy + max_z / self.dz
            advective_limit = (
                settings.cfl_limit / advective_rate
                if advective_rate > 0.0
                else transient_settings.time_step_cap
            )
            next_schedule_time = min(
                (
                    schedule_time
                    for schedule_time, _ in transient_settings.angle_of_attack_schedule
                    if schedule_time > time + time_tolerance
                ),
                default=transient_settings.end_time,
            )
            dt = min(
                transient_settings.time_step_cap,
                diffusion_limit,
                advective_limit,
                transient_settings.end_time - time,
                next_schedule_time - time,
            )
            if dt < transient_settings.minimum_time_step:
                raise RuntimeError(
                    f"stable time step {dt:.6g} is below minimum_time_step "
                    f"{transient_settings.minimum_time_step:.6g}"
                )

            next_time = time + dt
            if transient_settings.end_time - next_time <= time_tolerance:
                next_time = transient_settings.end_time
            else:
                for schedule_time, _ in transient_settings.angle_of_attack_schedule:
                    if abs(next_time - schedule_time) <= time_tolerance:
                        next_time = schedule_time
                        break
            current_angle = transient_settings.angle_of_attack_at(next_time)
            inlet_velocity = inlet_velocity_at(next_time)
            u_star, v_star, w_star = self._predict_velocity(
                u,
                v,
                w,
                pressure,
                dt,
                inlet_velocity,
                outlet_neumann=True,
            )
            self._apply_outlet_sponge(
                u_star,
                v_star,
                w_star,
                dt,
                inlet_velocity,
                transient_settings.outlet_sponge_length,
            )
            self._apply_face_boundaries(
                u_star, v_star, w_star, inlet_velocity=inlet_velocity
            )
            u_star[:, -1, :] = inlet_velocity[0]
            (
                u,
                v,
                w,
                pressure,
                divergence_after,
                pressure_residual,
            ) = self._project(
                u_star,
                v_star,
                w_star,
                pressure,
                dt,
                inlet_velocity,
                outlet_neumann=True,
            )
            time = next_time
            velocity_x, velocity_y, velocity_z = self._cell_velocity(u, v, w)
            speed_field = np.sqrt(
                velocity_x**2 + velocity_y**2 + velocity_z**2
            )
            speed_field[self._solid] = 0.0
            divergence_after[self._solid] = 0.0
            diagnostics = FiniteWingTransientIteration(
                iteration=len(history) + 1,
                time=time,
                time_step=dt,
                angle_of_attack_degrees=current_angle,
                max_speed=float(np.max(speed_field)),
                max_divergence=float(np.max(np.abs(divergence_after))),
                cfl_number=dt * advective_rate,
                pressure_residual=pressure_residual,
            )
            history.append(diagnostics)
            if observer is not None:
                observer(
                    diagnostics,
                    self._result(
                        u,
                        v,
                        w,
                        pressure,
                        history,
                        physical_time=time,
                        angle_of_attack_degrees=current_angle,
                    ),
                )

        return self._result(
            u,
            v,
            w,
            pressure,
            history,
            physical_time=time,
            angle_of_attack_degrees=current_angle,
        )
