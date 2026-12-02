"""Partitioned channel-flow and cantilever-beam FSI reference solver.

The fluid uses a staggered Cartesian projection method with direct forcing for
the fixed cylinder and regularized drag coupling for the flexible beam. The
beam is a linear Euler-Bernoulli finite-element model integrated with Newmark
average acceleration. This intentionally compact implementation is for
learning and workflow development; it is not a validated Turek-Hron solver.
"""

from __future__ import annotations

from dataclasses import dataclass
from math import isfinite
from numbers import Integral, Real
from collections.abc import Callable

import numpy as np
from numpy.typing import NDArray
from scipy.sparse import coo_matrix, csr_matrix
from scipy.sparse.linalg import spsolve

FloatArray = NDArray[np.float64]
FSIStepObserver = Callable[
    ["FSIStep", FloatArray, FloatArray, FloatArray, FloatArray, FloatArray], None
]


@dataclass(frozen=True, slots=True)
class FSISettings:
    """Geometry, material, and time controls for the Turek-Hron-style case.

    All values use SI units. The beam is attached to the downstream side of a
    fixed circular cylinder, with its undeformed centerline parallel to the
    channel and its free tip pointing downstream.
    """

    width: float = 2.5
    height: float = 0.41
    nx: int = 160
    ny: int = 32
    fluid_density: float = 1000.0
    dynamic_viscosity: float = 1.0
    inlet_mean_speed: float = 1.0
    cylinder_center_x: float = 0.2
    cylinder_center_y: float = 0.2
    cylinder_radius: float = 0.05
    beam_root_x: float = 0.25
    beam_root_y: float = 0.2
    beam_length: float = 0.35
    beam_thickness: float = 0.02
    beam_density: float = 10000.0
    youngs_modulus: float = 1.4e6
    beam_elements: int = 12
    time_step: float = 0.001
    max_steps: int | None = 2000
    end_time: float | None = None
    minimum_time_step: float = 1e-12
    cfl_limit: float = 0.4
    coupling_tolerance: float = 1e-6
    max_inner_iterations_per_time_step: int = 200

    def __post_init__(self) -> None:
        for name in (
            "width",
            "height",
            "fluid_density",
            "dynamic_viscosity",
            "beam_length",
            "beam_thickness",
            "beam_density",
            "youngs_modulus",
            "time_step",
            "minimum_time_step",
            "cylinder_radius",
            "coupling_tolerance",
        ):
            value = getattr(self, name)
            if isinstance(value, bool) or not isinstance(value, Real):
                raise TypeError(f"{name} must be a finite positive number")
            if not isfinite(value) or value <= 0.0:
                raise ValueError(f"{name} must be a finite positive number")
        for name in (
            "inlet_mean_speed",
            "cylinder_center_x",
            "cylinder_center_y",
            "beam_root_x",
            "beam_root_y",
        ):
            value = getattr(self, name)
            if isinstance(value, bool) or not isinstance(value, Real):
                raise TypeError(f"{name} must be a finite number")
            if not isfinite(value):
                raise ValueError(f"{name} must be a finite number")
        for name in ("nx", "ny", "beam_elements"):
            value = getattr(self, name)
            if isinstance(value, bool) or not isinstance(value, Integral):
                raise TypeError(f"{name} must be an integer")
            minimum = 4 if name in ("nx", "ny") else 2
            if value < minimum:
                raise ValueError(f"{name} must be at least {minimum}")
        if self.max_steps is not None:
            if isinstance(self.max_steps, bool) or not isinstance(self.max_steps, Integral):
                raise TypeError("max_steps must be a positive integer or None")
            if self.max_steps < 1:
                raise ValueError("max_steps must be a positive integer or None")
        if self.end_time is not None and (
            isinstance(self.end_time, bool)
            or not isinstance(self.end_time, Real)
            or not isfinite(self.end_time)
            or self.end_time <= 0.0
        ):
            raise ValueError("end_time must be a finite positive number or None")
        if self.max_steps is None and self.end_time is None:
            raise ValueError("at least one of max_steps or end_time must be set")
        if (
            isinstance(self.max_inner_iterations_per_time_step, bool)
            or not isinstance(self.max_inner_iterations_per_time_step, Integral)
            or self.max_inner_iterations_per_time_step < 1
        ):
            raise ValueError("max_inner_iterations_per_time_step must be a positive integer")
        if (
            isinstance(self.cfl_limit, bool)
            or not isinstance(self.cfl_limit, Real)
            or not isfinite(self.cfl_limit)
            or not 0.0 < self.cfl_limit <= 1.0
        ):
            raise ValueError("cfl_limit must be in (0, 1]")
        if self.minimum_time_step > self.time_step:
            raise ValueError("minimum_time_step must not exceed time_step")
        if self.inlet_mean_speed <= 0.0:
            raise ValueError("inlet_mean_speed must be positive")
        if not 0.0 < self.cylinder_center_y - self.cylinder_radius:
            raise ValueError("the cylinder must lie above the channel floor")
        if self.cylinder_center_y + self.cylinder_radius >= self.height:
            raise ValueError("the cylinder must lie below the channel ceiling")
        if self.beam_root_x < 0.0 or self.beam_root_x + self.beam_length >= self.width:
            raise ValueError("the beam must lie inside the channel")
        if not 0.0 < self.beam_root_y < self.height:
            raise ValueError("beam_root_y must lie inside the channel")


@dataclass(frozen=True, slots=True)
class FSIStep:
    """Diagnostics recorded after one completed coupled time step."""

    step: int
    time: float
    time_step: float
    max_speed: float
    max_divergence: float
    beam_tip_displacement: float
    beam_tip_velocity: float
    inner_iterations: int
    coupling_residual: float
    converged: bool


@dataclass(frozen=True, slots=True)
class FSIResult:
    """Final fields and diagnostics; converged means every completed step converged."""

    u: FloatArray
    v: FloatArray
    pressure: FloatArray
    beam_x: FloatArray
    beam_y: FloatArray
    beam_velocity: FloatArray
    history: tuple[FSIStep, ...]
    settings: FSISettings
    converged: bool
    termination_reason: str

    @property
    def steps(self) -> int:
        return len(self.history)

    @property
    def final_time(self) -> float:
        return self.history[-1].time if self.history else 0.0


def _assemble_pressure_matrix(nx: int, ny: int, dx: float, dy: float) -> csr_matrix:
    """Build -laplacian with Neumann sides/walls and zero correction at outlet."""
    rows: list[int] = []
    columns: list[int] = []
    values: list[float] = []
    for row in range(ny):
        for column in range(nx):
            index = row * nx + column
            diagonal = 0.0
            for next_row, next_column, coefficient, is_outlet in (
                (row, column - 1, 1.0 / dx**2, False),
                (row, column + 1, 1.0 / dx**2, column == nx - 1),
                (row - 1, column, 1.0 / dy**2, False),
                (row + 1, column, 1.0 / dy**2, False),
            ):
                if 0 <= next_row < ny and 0 <= next_column < nx:
                    neighbor = next_row * nx + next_column
                    rows.append(index)
                    columns.append(neighbor)
                    values.append(-coefficient)
                    diagonal += coefficient
                elif is_outlet:
                    # The correction is prescribed at the east face, half a
                    # cell away from the last pressure center.
                    diagonal += 2.0 * coefficient
            rows.append(index)
            columns.append(index)
            values.append(diagonal)
    return coo_matrix((values, (rows, columns)), shape=(nx * ny, nx * ny)).tocsr()


def _beam_matrices(
    elements: int, length: float, thickness: float, density: float, youngs_modulus: float
) -> tuple[FloatArray, FloatArray, FloatArray]:
    """Assemble planar Euler-Bernoulli stiffness/mass and node positions."""
    node_count = elements + 1
    dof_count = 2 * node_count
    element_length = length / elements
    area = thickness
    second_moment = thickness**3 / 12.0
    stiffness = np.zeros((dof_count, dof_count), dtype=np.float64)
    mass = np.zeros_like(stiffness)
    local_stiffness = youngs_modulus * second_moment / element_length**3 * np.array(
        [
            [12.0, 6.0 * element_length, -12.0, 6.0 * element_length],
            [6.0 * element_length, 4.0 * element_length**2, -6.0 * element_length, 2.0 * element_length**2],
            [-12.0, -6.0 * element_length, 12.0, -6.0 * element_length],
            [6.0 * element_length, 2.0 * element_length**2, -6.0 * element_length, 4.0 * element_length**2],
        ],
        dtype=np.float64,
    )
    local_mass = density * area * element_length / 420.0 * np.array(
        [
            [156.0, 22.0 * element_length, 54.0, -13.0 * element_length],
            [22.0 * element_length, 4.0 * element_length**2, 13.0 * element_length, -3.0 * element_length**2],
            [54.0, 13.0 * element_length, 156.0, -22.0 * element_length],
            [-13.0 * element_length, -3.0 * element_length**2, -22.0 * element_length, 4.0 * element_length**2],
        ],
        dtype=np.float64,
    )
    for element in range(elements):
        dofs = np.arange(2 * element, 2 * element + 4)
        stiffness[np.ix_(dofs, dofs)] += local_stiffness
        mass[np.ix_(dofs, dofs)] += local_mass
    return stiffness, mass, np.linspace(0.0, length, node_count, dtype=np.float64)


class FSISolver:
    """Advance channel flow coupled to a cantilever behind a fixed cylinder.

    The fluid and structure are advanced with a loose partitioned update.
    Transverse quadratic drag is integrated over the beam and distributed back
    to the fluid with a normalized regularized kernel. The step size resolves
    fluid advection and viscous diffusion.
    """

    def __init__(self, settings: FSISettings = FSISettings()) -> None:
        if not isinstance(settings, FSISettings):
            raise TypeError("settings must be an FSISettings instance")
        self.settings = settings
        self.dx = settings.width / settings.nx
        self.dy = settings.height / settings.ny
        self.x_cells = (np.arange(settings.nx) + 0.5) * self.dx
        self.y_cells = (np.arange(settings.ny) + 0.5) * self.dy
        self.x_faces = np.arange(settings.nx + 1) * self.dx
        self.y_faces = np.arange(settings.ny + 1) * self.dy
        self._pressure_matrix = _assemble_pressure_matrix(
            settings.nx, settings.ny, self.dx, self.dy
        )
        self._stiffness, self._mass, self._beam_s = _beam_matrices(
            settings.beam_elements,
            settings.beam_length,
            settings.beam_thickness,
            settings.beam_density,
            settings.youngs_modulus,
        )
        self._free_dofs = np.arange(2, self._stiffness.shape[0])

    def _inlet_profile(self) -> FloatArray:
        y = self.y_cells
        return 6.0 * self.settings.inlet_mean_speed * y * (self.settings.height - y) / self.settings.height**2

    def _initial_fields(self) -> tuple[FloatArray, FloatArray, FloatArray]:
        settings = self.settings
        u = np.zeros((settings.ny, settings.nx + 1), dtype=np.float64)
        v = np.zeros((settings.ny + 1, settings.nx), dtype=np.float64)
        pressure = np.zeros((settings.ny, settings.nx), dtype=np.float64)
        u[:, 0] = self._inlet_profile()
        return u, v, pressure

    def _beam_fluid_forces(
        self,
        v: FloatArray,
        displacement: FloatArray,
        beam_velocity: FloatArray,
    ) -> tuple[FloatArray, FloatArray]:
        """Spread transverse drag to the fluid and return equal beam loads."""
        settings = self.settings
        cell_v = 0.5 * (v[:-1, :] + v[1:, :])
        force_density = np.zeros_like(cell_v)
        nodal_load = np.zeros(len(self._beam_s), dtype=np.float64)
        sigma = max(0.5 * settings.beam_thickness, 0.75 * min(self.dx, self.dy))
        area = self.dx * self.dy
        ds = settings.beam_length / settings.beam_elements
        node_y = settings.beam_root_y + displacement[0::2]

        for node, x in enumerate(settings.beam_root_x + self._beam_s):
            y = node_y[node]
            nodal_ds = ds * (0.5 if node in (0, len(self._beam_s) - 1) else 1.0)
            weight = np.exp(
                -0.5
                * (
                    ((self.x_cells[None, :] - x) / sigma) ** 2
                    + ((self.y_cells[:, None] - y) / sigma) ** 2
                )
            )
            weight_sum = float(np.sum(weight))
            if weight_sum <= np.finfo(np.float64).tiny:
                raise RuntimeError("beam immersed-boundary kernel has zero support")
            weight /= weight_sum
            fluid_velocity = float(np.sum(weight * cell_v))
            relative_velocity = fluid_velocity - beam_velocity[node]
            nodal_force = (
                0.5
                * settings.fluid_density
                * settings.beam_thickness
                * abs(relative_velocity)
                * relative_velocity
                * nodal_ds
            )
            nodal_load[node] = nodal_force
            force_density -= nodal_force * weight / area
        return force_density, nodal_load

    def _advance_beam(
        self,
        displacement: FloatArray,
        velocity: FloatArray,
        acceleration: FloatArray,
        nodal_load: FloatArray,
        dt: float,
    ) -> tuple[FloatArray, FloatArray, FloatArray]:
        """Take one Newmark-beta step with a clamped root and free tip."""
        gamma = 0.5
        beta = 0.25
        dofs = self._free_dofs
        mass = self._mass[np.ix_(dofs, dofs)]
        stiffness = self._stiffness[np.ix_(dofs, dofs)]
        damping = 1e-4 * mass + 1e-5 * stiffness
        effective = mass + gamma * dt * damping + beta * dt**2 * stiffness
        predictor_displacement = (
            displacement[dofs]
            + dt * velocity[dofs]
            + dt**2 * (0.5 - beta) * acceleration[dofs]
        )
        predictor_velocity = velocity[dofs] + dt * (1.0 - gamma) * acceleration[dofs]
        force = np.zeros_like(displacement)
        force[0::2] = nodal_load
        rhs = (
            force[dofs]
            - damping @ predictor_velocity
            - stiffness @ predictor_displacement
        )
        next_acceleration = np.zeros_like(acceleration)
        next_acceleration[dofs] = np.linalg.solve(effective, rhs)
        next_displacement = predictor_displacement + beta * dt**2 * next_acceleration[dofs]
        next_velocity = predictor_velocity + gamma * dt * next_acceleration[dofs]
        new_displacement = np.zeros_like(displacement)
        new_velocity = np.zeros_like(velocity)
        new_acceleration = np.zeros_like(acceleration)
        new_displacement[dofs] = next_displacement
        new_velocity[dofs] = next_velocity
        new_acceleration[dofs] = next_acceleration[dofs]
        return new_displacement, new_velocity, new_acceleration

    def _predict_velocity(
        self,
        u: FloatArray,
        v: FloatArray,
        pressure: FloatArray,
        dt: float,
        force_density: FloatArray,
        *,
        temporal_u: FloatArray,
        temporal_v: FloatArray,
    ) -> tuple[FloatArray, FloatArray]:
        """Predict from fixed time-level storage and current nonlinear iterates."""
        settings = self.settings
        density = settings.fluid_density
        nu = settings.dynamic_viscosity / density
        predicted_u = u.copy()
        predicted_v = v.copy()
        uc = u[:, 1:-1]
        vc = v[1:-1, :]
        temporal_uc = temporal_u[:, 1:-1]
        temporal_vc = temporal_v[1:-1, :]

        u_x = np.where(
            uc >= 0.0,
            (uc - u[:, :-2]) / self.dx,
            (u[:, 2:] - uc) / self.dx,
        )
        v_at_u = 0.25 * (
            v[:-1, :-1] + v[:-1, 1:] + v[1:, :-1] + v[1:, 1:]
        )
        u_extended_y = np.pad(uc, ((1, 1), (0, 0)), mode="edge")
        u_extended_y[0, :] = -uc[0, :]
        u_extended_y[-1, :] = -uc[-1, :]
        u_y_positive = (u_extended_y[1:-1, :] - u_extended_y[:-2, :]) / self.dy
        u_y_negative = (u_extended_y[2:, :] - u_extended_y[1:-1, :]) / self.dy
        u_y = np.where(v_at_u >= 0.0, u_y_positive, u_y_negative)
        u_lap_y = np.empty_like(uc)
        u_lap_y[1:-1, :] = (uc[2:, :] - 2.0 * uc[1:-1, :] + uc[:-2, :]) / self.dy**2
        u_lap_y[0, :] = (uc[1, :] - 3.0 * uc[0, :]) / self.dy**2
        u_lap_y[-1, :] = (uc[-2, :] - 3.0 * uc[-1, :]) / self.dy**2
        u_lap_x = (u[:, 2:] - 2.0 * uc + u[:, :-2]) / self.dx**2
        u_pressure = (pressure[:, 1:] - pressure[:, :-1]) / self.dx
        u_force = 0.5 * (force_density[:, :-1] + force_density[:, 1:])
        u_conv = uc * u_x + v_at_u * u_y
        predicted_u[:, 1:-1] = temporal_uc + dt * (
            -u_conv + nu * (u_lap_x + u_lap_y) - u_pressure / density + u_force / density
        )

        v_y = np.where(
            vc >= 0.0,
            (vc - v[:-2, :]) / self.dy,
            (v[2:, :] - vc) / self.dy,
        )
        v_extended_x = np.pad(vc, ((0, 0), (1, 1)), mode="edge")
        v_extended_x[:, 0] = -vc[:, 0]
        v_extended_x[:, -1] = -vc[:, -1]
        v_x_positive = (v_extended_x[:, 1:-1] - v_extended_x[:, :-2]) / self.dx
        v_x_negative = (v_extended_x[:, 2:] - v_extended_x[:, 1:-1]) / self.dx
        u_at_v = 0.25 * (
            u[:-1, :-1] + u[:-1, 1:] + u[1:, :-1] + u[1:, 1:]
        )
        v_x = np.where(u_at_v >= 0.0, v_x_positive, v_x_negative)
        v_lap_y = (v[2:, :] - 2.0 * vc + v[:-2, :]) / self.dy**2
        v_lap_x = np.empty_like(vc)
        v_lap_x[:, 1:-1] = (vc[:, 2:] - 2.0 * vc[:, 1:-1] + vc[:, :-2]) / self.dx**2
        v_lap_x[:, 0] = (vc[:, 1] - 3.0 * vc[:, 0]) / self.dx**2
        v_lap_x[:, -1] = (vc[:, -2] - 3.0 * vc[:, -1]) / self.dx**2
        v_pressure = (pressure[1:, :] - pressure[:-1, :]) / self.dy
        v_force = 0.5 * (force_density[:-1, :] + force_density[1:, :])
        v_conv = u_at_v * v_x + vc * v_y
        predicted_v[1:-1, :] = temporal_vc + dt * (
            -v_conv + nu * (v_lap_x + v_lap_y) - v_pressure / density + v_force / density
        )

        predicted_u[:, 0] = self._inlet_profile()
        predicted_u[:, -1] = predicted_u[:, -2]
        predicted_v[0, :] = 0.0
        predicted_v[-1, :] = 0.0

        # Direct forcing for the fixed cylinder on staggered velocity faces.
        radius_squared = settings.cylinder_radius**2
        cylinder_u = (
            (self.x_faces[None, :] - settings.cylinder_center_x) ** 2
            + (self.y_cells[:, None] - settings.cylinder_center_y) ** 2
        ) <= radius_squared
        cylinder_v = (
            (self.x_cells[None, :] - settings.cylinder_center_x) ** 2
            + (self.y_faces[:, None] - settings.cylinder_center_y) ** 2
        ) <= radius_squared
        predicted_u[cylinder_u] = 0.0
        predicted_v[cylinder_v] = 0.0
        predicted_u[:, 0] = self._inlet_profile()
        return predicted_u, predicted_v

    def _project(
        self, u_star: FloatArray, v_star: FloatArray, pressure: FloatArray, dt: float
    ) -> tuple[FloatArray, FloatArray, FloatArray]:
        """Correct face velocities and pressure using a Dirichlet outlet."""
        settings = self.settings
        divergence = (
            (u_star[:, 1:] - u_star[:, :-1]) / self.dx
            + (v_star[1:, :] - v_star[:-1, :]) / self.dy
        )
        rhs = (-settings.fluid_density / dt * divergence).ravel()
        correction_values = np.asarray(spsolve(self._pressure_matrix, rhs))
        if not np.all(np.isfinite(correction_values)):
            raise RuntimeError("pressure-correction solve produced non-finite values")
        correction = correction_values.reshape((settings.ny, settings.nx))
        u = u_star.copy()
        v = v_star.copy()
        u[:, 1:-1] -= (
            dt
            / settings.fluid_density
            * (correction[:, 1:] - correction[:, :-1])
            / self.dx
        )
        u[:, -1] -= (
            dt
            / settings.fluid_density
            * (0.0 - correction[:, -1])
            / (0.5 * self.dx)
        )
        v[1:-1, :] -= (
            dt
            / settings.fluid_density
            * (correction[1:, :] - correction[:-1, :])
            / self.dy
        )
        u[:, 0] = self._inlet_profile()
        v[0, :] = 0.0
        v[-1, :] = 0.0
        pressure = pressure + correction
        pressure -= np.mean(pressure)
        return u, v, pressure

    @staticmethod
    def _relative_change(new_values: FloatArray, old_values: FloatArray) -> float:
        """Return a normalized infinity-norm change for one coupling variable."""
        scale = max(1.0, float(np.max(np.abs(new_values))))
        return float(np.max(np.abs(new_values - old_values)) / scale)

    def run(self, observer: FSIStepObserver | None = None) -> FSIResult:
        """Run transient physical steps with bounded inner coupling iterations.

        ``max_steps`` and ``end_time`` are independent stopping limits. Each
        physical step holds the previous-time fluid and beam states fixed while
        iterating the coupled fluid/structure update to ``coupling_tolerance``.
        """
        if observer is not None and not callable(observer):
            raise TypeError("observer must be callable")
        settings = self.settings
        u, v, pressure = self._initial_fields()
        dof_count = self._stiffness.shape[0]
        displacement = np.zeros(dof_count, dtype=np.float64)
        beam_velocity_dofs = np.zeros_like(displacement)
        acceleration = np.zeros_like(displacement)
        history: list[FSIStep] = []
        nu = settings.dynamic_viscosity / settings.fluid_density
        diffusion_limit = 0.2 / (nu * (1.0 / self.dx**2 + 1.0 / self.dy**2))
        time = 0.0
        step = 0
        converged = True
        termination_reason = "maximum_steps_reached"
        while settings.max_steps is None or step < settings.max_steps:
            time_tolerance = (
                1e-14 * max(1.0, settings.end_time)
                if settings.end_time is not None
                else 0.0
            )
            if settings.end_time is not None and time >= settings.end_time - time_tolerance:
                time = settings.end_time
                converged = True
                termination_reason = "final_time_reached"
                break

            max_u = max(float(np.max(np.abs(u))), float(np.max(self._inlet_profile())))
            max_v = max(
                float(np.max(np.abs(v))),
                float(np.max(np.abs(beam_velocity_dofs[0::2]))),
            )
            advective_rate = max_u / self.dx + max_v / self.dy
            advective_limit = (
                settings.cfl_limit / advective_rate
                if advective_rate > 0.0
                else settings.time_step
            )
            dt = min(settings.time_step, diffusion_limit, advective_limit)
            if settings.end_time is not None:
                dt = min(dt, settings.end_time - time)
            if dt < settings.minimum_time_step:
                raise RuntimeError(
                    f"stable time step {dt:.6g} is below minimum_time_step "
                    f"{settings.minimum_time_step:.6g}"
                )

            old_u = u.copy()
            old_v = v.copy()
            old_pressure = pressure.copy()
            old_displacement = displacement.copy()
            old_beam_velocity = beam_velocity_dofs.copy()
            old_acceleration = acceleration.copy()
            iterate_u = old_u.copy()
            iterate_v = old_v.copy()
            iterate_pressure = old_pressure.copy()
            iterate_displacement = old_displacement.copy()
            iterate_beam_velocity = old_beam_velocity.copy()
            step_converged = False
            coupling_residual = float("inf")

            for inner_iteration in range(
                1, settings.max_inner_iterations_per_time_step + 1
            ):
                cell_force, beam_load = self._beam_fluid_forces(
                    iterate_v,
                    iterate_displacement,
                    iterate_beam_velocity[0::2],
                )
                candidate_displacement, candidate_beam_velocity, candidate_acceleration = (
                    self._advance_beam(
                        old_displacement,
                        old_beam_velocity,
                        old_acceleration,
                        beam_load,
                        dt,
                    )
                )
                cell_force, _ = self._beam_fluid_forces(
                    iterate_v,
                    candidate_displacement,
                    candidate_beam_velocity[0::2],
                )
                u_star, v_star = self._predict_velocity(
                    iterate_u,
                    iterate_v,
                    iterate_pressure,
                    dt,
                    cell_force,
                    temporal_u=old_u,
                    temporal_v=old_v,
                )
                candidate_u, candidate_v, candidate_pressure = self._project(
                    u_star, v_star, iterate_pressure, dt
                )
                coupling_residual = max(
                    self._relative_change(candidate_u, iterate_u),
                    self._relative_change(candidate_v, iterate_v),
                    self._relative_change(candidate_pressure, iterate_pressure),
                    self._relative_change(candidate_displacement, iterate_displacement),
                    self._relative_change(candidate_beam_velocity, iterate_beam_velocity),
                )
                if coupling_residual <= settings.coupling_tolerance:
                    step_converged = True
                    u = candidate_u
                    v = candidate_v
                    pressure = candidate_pressure
                    displacement = candidate_displacement
                    beam_velocity_dofs = candidate_beam_velocity
                    acceleration = candidate_acceleration
                    break

                iterate_u = candidate_u
                iterate_v = candidate_v
                iterate_pressure = candidate_pressure
                iterate_displacement = candidate_displacement
                iterate_beam_velocity = candidate_beam_velocity
                displacement = candidate_displacement
                beam_velocity_dofs = candidate_beam_velocity
                acceleration = candidate_acceleration
            else:
                u = candidate_u
                v = candidate_v
                pressure = candidate_pressure

            step += 1
            step_time = time + dt
            if (
                settings.end_time is not None
                and settings.end_time - step_time <= time_tolerance
            ):
                step_time = settings.end_time
                dt = step_time - time
            time = step_time
            divergence = (
                (u[:, 1:] - u[:, :-1]) / self.dx
                + (v[1:, :] - v[:-1, :]) / self.dy
            )
            speed = np.sqrt(
                (0.5 * (u[:, :-1] + u[:, 1:])) ** 2
                + (0.5 * (v[:-1, :] + v[1:, :])) ** 2
            )
            tip_displacement = float(displacement[-2])
            tip_velocity = float(beam_velocity_dofs[-2])
            diagnostic = FSIStep(
                step=step,
                time=time,
                time_step=dt,
                max_speed=float(np.max(speed)),
                max_divergence=float(np.max(np.abs(divergence))),
                beam_tip_displacement=tip_displacement,
                beam_tip_velocity=tip_velocity,
                inner_iterations=inner_iteration,
                coupling_residual=coupling_residual,
                converged=step_converged,
            )
            history.append(diagnostic)
            if observer is not None:
                observer(
                    diagnostic,
                    u.copy(),
                    v.copy(),
                    pressure.copy(),
                    settings.beam_root_x + self._beam_s.copy(),
                    settings.beam_root_y + displacement[0::2].copy(),
                )
            if not step_converged:
                converged = False
                termination_reason = "time_step_not_converged"
                break
            if settings.end_time is not None and time >= settings.end_time - time_tolerance:
                time = settings.end_time
                converged = True
                termination_reason = "final_time_reached"
                break

        beam_x = settings.beam_root_x + self._beam_s
        beam_y = settings.beam_root_y + displacement[0::2]
        return FSIResult(
            u=u.copy(),
            v=v.copy(),
            pressure=pressure.copy(),
            beam_x=beam_x,
            beam_y=beam_y,
            beam_velocity=beam_velocity_dofs[0::2].copy(),
            history=tuple(history),
            settings=settings,
            converged=converged,
            termination_reason=termination_reason,
        )
