"""Static and live flow/vorticity plots for finite-wing runs."""

from __future__ import annotations

from pathlib import Path

import numpy as np

from .solver import FiniteWingIteration, FiniteWingResult, FiniteWingSettings


def _vorticity_x(result: FiniteWingResult) -> np.ndarray:
    """Compute streamwise vorticity on the cell-centered grid."""
    spacing_y = result.settings.length_y / result.settings.ny
    spacing_z = result.settings.length_z / result.settings.nz
    d_w_dy = np.gradient(result.velocity_z, spacing_y, axis=0)
    d_v_dz = np.gradient(result.velocity_y, spacing_z, axis=2)
    streamwise_vorticity = d_w_dy - d_v_dz
    streamwise_vorticity[result.solid_mask] = 0.0
    return streamwise_vorticity


def _integrate_wake_streamlines(
    result: FiniteWingResult,
) -> list[np.ndarray]:
    """Integrate 3D streamlines from just behind the wing through its wake."""
    from scipy.interpolate import RegularGridInterpolator

    settings = result.settings
    trailing_edge = settings.wing_leading_edge_x + settings.wing_chord
    x_start = trailing_edge + 0.1 * settings.wing_chord
    x_end = float(result.x_centers[-1])
    if x_start >= x_end:
        return []

    center_y = 0.5 * settings.length_y
    center_z = 0.5 * settings.length_z
    seed_y = np.linspace(
        max(float(result.y_centers[0]), center_y - 0.5 * settings.wing_chord),
        min(float(result.y_centers[-1]), center_y + 0.5 * settings.wing_chord),
        7,
    )
    seed_z = np.linspace(
        max(
            float(result.z_centers[0]),
            center_z - 0.5 * settings.wing_span - 0.15 * settings.wing_chord,
        ),
        min(
            float(result.z_centers[-1]),
            center_z + 0.5 * settings.wing_span + 0.15 * settings.wing_chord,
        ),
        9,
    )
    points = np.array(
        [(x_start, y, z) for y in seed_y for z in seed_z],
        dtype=np.float64,
    )
    if points.size == 0:
        return []

    interpolation_grid = (
        result.y_centers,
        result.x_centers,
        result.z_centers,
    )
    interpolators = tuple(
        RegularGridInterpolator(
            interpolation_grid,
            velocity,
            bounds_error=False,
            fill_value=np.nan,
        )
        for velocity in (result.velocity_x, result.velocity_y, result.velocity_z)
    )
    solid_interpolator = RegularGridInterpolator(
        interpolation_grid,
        result.solid_mask.astype(np.float64),
        bounds_error=False,
        fill_value=1.0,
    )

    def slopes(
        x: float, y: np.ndarray, z: np.ndarray
    ) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        samples = np.column_stack((y, np.full_like(y, x), z))
        u, v, w = (interpolator(samples) for interpolator in interpolators)
        solid_fraction = solid_interpolator(samples)
        valid = (
            np.isfinite(u)
            & np.isfinite(v)
            & np.isfinite(w)
            & (u > 1e-10)
            & (solid_fraction < 0.25)
        )
        dy_dx = np.divide(v, u, out=np.zeros_like(v), where=valid)
        dz_dx = np.divide(w, u, out=np.zeros_like(w), where=valid)
        return dy_dx, dz_dx, valid

    paths = [[point.copy()] for point in points]
    active = np.ones(len(points), dtype=bool)
    step_x = 0.5 * settings.length_x / settings.nx
    x = x_start

    while x < x_end and np.any(active):
        step = min(step_x, x_end - x)
        y = points[:, 1]
        z = points[:, 2]
        k1y, k1z, valid1 = slopes(x, y, z)
        k2y, k2z, valid2 = slopes(
            x + 0.5 * step,
            y + 0.5 * step * k1y,
            z + 0.5 * step * k1z,
        )
        k3y, k3z, valid3 = slopes(
            x + 0.5 * step,
            y + 0.5 * step * k2y,
            z + 0.5 * step * k2z,
        )
        k4y, k4z, valid4 = slopes(
            x + step,
            y + step * k3y,
            z + step * k3z,
        )
        next_y = y + (step / 6.0) * (k1y + 2.0 * k2y + 2.0 * k3y + k4y)
        next_z = z + (step / 6.0) * (k1z + 2.0 * k2z + 2.0 * k3z + k4z)
        valid = (
            active
            & valid1
            & valid2
            & valid3
            & valid4
            & (next_y >= result.y_centers[0])
            & (next_y <= result.y_centers[-1])
            & (next_z >= result.z_centers[0])
            & (next_z <= result.z_centers[-1])
        )
        next_x = x + step
        for index in np.flatnonzero(valid):
            points[index] = (next_x, next_y[index], next_z[index])
            paths[index].append(points[index].copy())
        active &= valid
        x = next_x

    return [np.asarray(path) for path in paths if len(path) > 1]


def _draw_finite_wing_result(
    result: FiniteWingResult,
    *,
    flow_figure=None,
    vorticity_figure=None,
    streamline_figure=None,
):
    """Draw the shared mid-span, tip-vorticity, and 3D-wake views."""
    import matplotlib.pyplot as plt
    from matplotlib.patches import Rectangle

    settings = result.settings
    x_edges = np.linspace(0.0, settings.length_x, settings.nx + 1)
    y_edges = np.linspace(0.0, settings.length_y, settings.ny + 1)
    span_index = settings.nz // 2
    midspan_speed = np.sqrt(
        result.velocity_x[:, :, span_index] ** 2
        + result.velocity_y[:, :, span_index] ** 2
    )
    vorticity_x = _vorticity_x(result)
    trailing_edge = settings.wing_leading_edge_x + settings.wing_chord
    requested_slices = (
        trailing_edge + 0.25 * settings.wing_chord,
        trailing_edge + 0.75 * settings.wing_chord,
        trailing_edge + 1.5 * settings.wing_chord,
    )
    slice_indices = tuple(
        min(
            settings.nx - 1,
            max(0, int(np.argmin(np.abs(result.x_centers - position)))),
        )
        for position in requested_slices
    )
    vorticity_maximum = max(
        float(np.max(np.abs(vorticity_x[:, index, :]))) for index in slice_indices
    )
    vorticity_limit = max(vorticity_maximum, 1e-12)
    if flow_figure is None:
        flow_figure = plt.figure(figsize=(10, 5), constrained_layout=True)
    else:
        flow_figure.clear()
    flow_axis = flow_figure.subplots()
    speed_plot = flow_axis.pcolormesh(
        x_edges,
        y_edges,
        midspan_speed,
        shading="flat",
        cmap="viridis",
    )
    flow_axis.streamplot(
        result.x_centers,
        result.y_centers,
        result.velocity_x[:, :, span_index],
        result.velocity_y[:, :, span_index],
        color="white",
        density=1.1,
        linewidth=0.7,
    )
    wing_y = 0.5 * settings.length_y
    flow_axis.add_patch(
        Rectangle(
            (settings.wing_leading_edge_x, wing_y - 0.5 * settings.wing_thickness),
            settings.wing_chord,
            settings.wing_thickness,
            facecolor="0.2",
            edgecolor="white",
            linewidth=0.8,
        )
    )
    flow_figure.colorbar(speed_plot, ax=flow_axis, label="Speed (m/s)")
    angle = (
        settings.angle_of_attack_degrees
        if result.angle_of_attack_degrees is None
        else result.angle_of_attack_degrees
    )
    if result.physical_time is None:
        flow_title = (
            f"Steady mid-span flow after iteration {result.iterations} "
            f"(AoA={angle:g} deg)"
        )
        vorticity_title = f"Steady wing-tip wake after iteration {result.iterations}"
    else:
        flow_title = (
            f"Transient mid-span flow at t={result.physical_time:.3g} s "
            f"(AoA={angle:g} deg)"
        )
        vorticity_title = f"Transient wing-tip wake at t={result.physical_time:.3g} s"
    flow_axis.set(
        title=flow_title,
        xlabel="x (m)",
        ylabel="y (m)",
        xlim=(0.0, settings.length_x),
        ylim=(0.0, settings.length_y),
    )
    flow_axis.set_aspect("equal", adjustable="box")

    if streamline_figure is None:
        streamline_figure = plt.figure(figsize=(11, 6), constrained_layout=True)
    else:
        streamline_figure.clear()
    streamline_axis = streamline_figure.add_subplot(111, projection="3d")
    streamlines = _integrate_wake_streamlines(result)
    if streamlines:
        from mpl_toolkits.mplot3d.art3d import Line3DCollection, Poly3DCollection
        from matplotlib.colors import TwoSlopeNorm
        from scipy.interpolate import RegularGridInterpolator

        flow_angle = np.deg2rad(angle)
        cos_angle = np.cos(flow_angle)
        sin_angle = np.sin(flow_angle)

        def to_freestream_coordinates(points: np.ndarray) -> np.ndarray:
            relative_y = points[:, 1] - wing_y
            relative_x = points[:, 0] - settings.wing_leading_edge_x
            return np.column_stack(
                (
                    settings.wing_leading_edge_x
                    + relative_x * cos_angle
                    - relative_y * sin_angle,
                    wing_y + relative_x * sin_angle + relative_y * cos_angle,
                    points[:, 2],
                )
            )

        segments = np.concatenate(
            [
                np.stack(
                    (
                        to_freestream_coordinates(path[:-1]),
                        to_freestream_coordinates(path[1:]),
                    ),
                    axis=1,
                )
                for path in streamlines
            ],
            axis=0,
        )
        vorticity_interpolator = RegularGridInterpolator(
            (result.y_centers, result.x_centers, result.z_centers),
            vorticity_x,
            bounds_error=False,
            fill_value=0.0,
        )
        segment_vorticity = np.concatenate(
            [
                0.5
                * (
                    vorticity_interpolator(
                        np.column_stack(
                            (path[:-1, 1], path[:-1, 0], path[:-1, 2])
                        )
                    )
                    + vorticity_interpolator(
                        np.column_stack(
                            (path[1:, 1], path[1:, 0], path[1:, 2])
                        )
                    )
                )
                for path in streamlines
            ]
        )
        vorticity_scale = max(float(np.max(np.abs(segment_vorticity))), 1e-12)
        streamline_collection = Line3DCollection(
            segments,
            cmap="RdBu_r",
            norm=TwoSlopeNorm(
                vmin=-vorticity_scale,
                vcenter=0.0,
                vmax=vorticity_scale,
            ),
            linewidth=1.1,
            alpha=0.9,
        )
        streamline_collection.set_array(segment_vorticity)
        streamline_axis.add_collection3d(streamline_collection)
        streamline_figure.colorbar(
            streamline_collection,
            ax=streamline_axis,
            label="Streamwise vorticity (1/s)",
            shrink=0.72,
            pad=0.08,
        )

        x0 = settings.wing_leading_edge_x
        x1 = x0 + settings.wing_chord
        y0 = wing_y - 0.5 * settings.wing_thickness
        y1 = wing_y + 0.5 * settings.wing_thickness
        z0 = 0.5 * (settings.length_z - settings.wing_span)
        z1 = 0.5 * (settings.length_z + settings.wing_span)
        wing_faces = [
            [(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0)],
            [(x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)],
            [(x0, y0, z0), (x1, y0, z0), (x1, y0, z1), (x0, y0, z1)],
            [(x0, y1, z0), (x1, y1, z0), (x1, y1, z1), (x0, y1, z1)],
            [(x0, y0, z0), (x0, y1, z0), (x0, y1, z1), (x0, y0, z1)],
            [(x1, y0, z0), (x1, y1, z0), (x1, y1, z1), (x1, y0, z1)],
        ]
        streamline_axis.add_collection3d(
            Poly3DCollection(
                [
                    to_freestream_coordinates(np.asarray(face))
                    for face in wing_faces
                ],
                facecolors="0.25",
                edgecolors="black",
                linewidths=0.5,
                alpha=1.0,
            )
        )

        domain_corners = np.array(
            [
                (x, y, z)
                for x in (0.0, settings.length_x)
                for y in (0.0, settings.length_y)
                for z in (0.0, settings.length_z)
            ]
        )
        aligned_domain = to_freestream_coordinates(domain_corners)
        streamline_axis.set_xlim(
            float(np.min(aligned_domain[:, 0])),
            float(np.max(aligned_domain[:, 0])),
        )
        streamline_axis.set_ylim(
            float(np.min(aligned_domain[:, 1])),
            float(np.max(aligned_domain[:, 1])),
        )
        streamline_axis.set_zlim(0.0, settings.length_z)

    streamline_axis.set(
        xlabel="Freestream coordinate (m)",
        ylabel="Cross-flow coordinate (m)",
        zlabel="z (m)",
    )
    x_limits = streamline_axis.get_xlim()
    y_limits = streamline_axis.get_ylim()
    streamline_axis.set_box_aspect(
        (x_limits[1] - x_limits[0], y_limits[1] - y_limits[0], settings.length_z)
    )
    streamline_axis.view_init(elev=25, azim=-55)
    if result.physical_time is None:
        streamline_title = (
            f"Freestream-aligned 3D wake streamlines after iteration "
            f"{result.iterations} "
            f"(AoA={angle:g} deg)"
        )
    else:
        streamline_title = (
            f"Transient freestream-aligned 3D wake streamlines "
            f"at t={result.physical_time:.3g} s "
            f"(AoA={angle:g} deg)"
        )
    streamline_axis.set_title(streamline_title)

    if vorticity_figure is None:
        vorticity_figure = plt.figure(figsize=(14, 4.5), constrained_layout=True)
    else:
        vorticity_figure.clear()
    vorticity_axes = vorticity_figure.subplots(1, len(slice_indices))
    vorticity_plot = None
    for axis, index in zip(vorticity_axes, slice_indices):
        vorticity_slice = vorticity_x[:, index, :]
        vorticity_plot = axis.pcolormesh(
            result.z_centers,
            result.y_centers,
            vorticity_slice,
            shading="gouraud",
            cmap="RdBu_r",
            vmin=-vorticity_limit,
            vmax=vorticity_limit,
        )
        induced_y = result.velocity_y[:, index, :] - settings.inlet_velocity[1]
        induced_z = result.velocity_z[:, index, :]
        if np.any(np.hypot(induced_y, induced_z) > 1e-12):
            axis.streamplot(
                result.z_centers,
                result.y_centers,
                induced_z,
                induced_y,
                color="black",
                density=0.85,
                linewidth=0.55,
                arrowsize=0.75,
            )
        axis.set(
            title=f"x={result.x_centers[index]:.3g} m",
            xlabel="Spanwise z (m)",
            ylabel="Vertical y (m)",
            xlim=(0.0, settings.length_z),
            ylim=(0.0, settings.length_y),
        )
        axis.set_aspect("equal", adjustable="box")
    assert vorticity_plot is not None
    vorticity_figure.colorbar(
        vorticity_plot,
        ax=list(vorticity_axes),
        label="Streamwise vorticity (1/s)",
    )
    vorticity_figure.suptitle(
        f"{vorticity_title} "
        "(black lines: induced cross-plane streamlines)"
    )
    return flow_figure, vorticity_figure, streamline_figure


def _plot_paths(output_directory: str | Path) -> dict[str, Path]:
    output_path = Path(output_directory)
    output_path.mkdir(parents=True, exist_ok=True)
    return {
        "midspan": output_path / "finite_wing_midspan.png",
        "tip_vorticity": output_path / "finite_wing_tip_vorticity.png",
        "streamlines": output_path / "finite_wing_3d_streamlines.png",
    }


def plot_finite_wing_result(
    result: FiniteWingResult,
    output_directory: str | Path,
    *,
    show: bool = False,
) -> dict[str, Path]:
    """Save mid-span, downstream-vorticity, and 3D-wake plots."""
    if not isinstance(result, FiniteWingResult):
        raise TypeError("result must be a FiniteWingResult")
    if not isinstance(show, bool):
        raise TypeError("show must be a bool")
    if not result.history:
        raise ValueError("result must contain at least one completed iteration")

    import matplotlib.pyplot as plt

    flow_figure, vorticity_figure, streamline_figure = _draw_finite_wing_result(
        result
    )
    paths = _plot_paths(output_directory)
    flow_figure.savefig(paths["midspan"], dpi=160)
    vorticity_figure.savefig(paths["tip_vorticity"], dpi=160)
    streamline_figure.savefig(paths["streamlines"], dpi=160)
    if show:
        plt.show()
    plt.close(flow_figure)
    plt.close(vorticity_figure)
    plt.close(streamline_figure)
    return paths


class LiveFiniteWingPlotter:
    """Update all finite-wing plots after every steady or transient step."""

    def __init__(
        self, settings: FiniteWingSettings, output_directory: str | Path
    ) -> None:
        import matplotlib.pyplot as plt

        if not isinstance(settings, FiniteWingSettings):
            raise TypeError("settings must be a FiniteWingSettings instance")
        if plt.get_backend().lower() in {
            "agg",
            "pdf",
            "ps",
            "svg",
            "cairo",
            "template",
        }:
            raise RuntimeError(
                "live visualization requires an interactive Matplotlib backend; "
                "use --mode save for headless runs"
            )
        self._plt = plt
        self._output_directory = Path(output_directory)
        self._output_directory.mkdir(parents=True, exist_ok=True)
        self._flow_figure = None
        self._vorticity_figure = None
        self._streamline_figure = None

    def __call__(
        self, diagnostics: FiniteWingIteration, result: FiniteWingResult
    ) -> None:
        """Refresh both live plots with a copied iteration snapshot."""
        if diagnostics.iteration != result.iterations:
            raise ValueError("diagnostics iteration must match the result history")
        (
            self._flow_figure,
            self._vorticity_figure,
            self._streamline_figure,
        ) = _draw_finite_wing_result(
            result,
            flow_figure=self._flow_figure,
            vorticity_figure=self._vorticity_figure,
            streamline_figure=self._streamline_figure,
        )
        self._plt.show(block=False)
        self._flow_figure.canvas.draw_idle()
        self._vorticity_figure.canvas.draw_idle()
        self._streamline_figure.canvas.draw_idle()
        self._plt.pause(0.001)

    def finish(
        self, result: FiniteWingResult, *, show: bool = True
    ) -> dict[str, Path]:
        """Save the final live views and optionally leave them open."""
        if not isinstance(result, FiniteWingResult):
            raise TypeError("result must be a FiniteWingResult")
        if not isinstance(show, bool):
            raise TypeError("show must be a bool")
        if not result.history:
            raise ValueError("result must contain at least one completed iteration")

        (
            self._flow_figure,
            self._vorticity_figure,
            self._streamline_figure,
        ) = _draw_finite_wing_result(
            result,
            flow_figure=self._flow_figure,
            vorticity_figure=self._vorticity_figure,
            streamline_figure=self._streamline_figure,
        )
        paths = _plot_paths(self._output_directory)
        self._flow_figure.savefig(paths["midspan"], dpi=160)
        self._vorticity_figure.savefig(paths["tip_vorticity"], dpi=160)
        self._streamline_figure.savefig(paths["streamlines"], dpi=160)
        self._plt.ioff()
        if show:
            self._plt.show()
        self._plt.close(self._flow_figure)
        self._plt.close(self._vorticity_figure)
        self._plt.close(self._streamline_figure)
        return paths
