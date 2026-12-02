"""Static and live plots for fluid fields and beam motion from an FSI run."""

from __future__ import annotations

from pathlib import Path

import numpy as np

from .solver import FSIResult, FSISettings, FSIStep, FloatArray


def _draw_fields(
    settings: FSISettings,
    u: FloatArray,
    v: FloatArray,
    pressure: FloatArray,
    beam_x: FloatArray,
    beam_y: FloatArray,
    figure=None,
):
    """Draw the shared speed/streamline and pressure/geometry figure."""
    import matplotlib.pyplot as plt
    from matplotlib.patches import Circle

    if figure is None:
        figure, axes = plt.subplots(1, 2, figsize=(13, 4.5), constrained_layout=True)
    else:
        figure.clear()
        axes = figure.subplots(1, 2)

    x = (np.arange(settings.nx, dtype=np.float64) + 0.5) * settings.width / settings.nx
    y = (np.arange(settings.ny, dtype=np.float64) + 0.5) * settings.height / settings.ny
    x_grid, y_grid = np.meshgrid(x, y)
    u_center = 0.5 * (u[:, :-1] + u[:, 1:])
    v_center = 0.5 * (v[:-1, :] + v[1:, :])
    speed = np.hypot(u_center, v_center)
    maximum_deflection = float(np.max(np.abs(beam_y - settings.beam_root_y)))
    target_display_deflection = 0.03 * settings.height
    display_scale = (
        max(1.0, target_display_deflection / maximum_deflection)
        if maximum_deflection > 0.0
        else 1.0
    )
    displayed_beam_y = settings.beam_root_y + (
        beam_y - settings.beam_root_y
    ) * display_scale

    figure.suptitle(f"Beam deflection display scale: x{display_scale:.3g}")
    speed_plot = axes[0].pcolormesh(
        x_grid, y_grid, speed, shading="auto", cmap="viridis"
    )
    axes[0].streamplot(
        x,
        y,
        u_center,
        v_center,
        color="white",
        density=1.1,
        linewidth=0.6,
    )
    axes[0].set_title("Fluid speed and streamlines")
    figure.colorbar(speed_plot, ax=axes[0], label="Speed (m/s)")

    pressure_plot = axes[1].pcolormesh(
        x_grid, y_grid, pressure, shading="auto", cmap="coolwarm"
    )
    axes[1].set_title("Pressure")
    figure.colorbar(pressure_plot, ax=axes[1], label="Pressure (Pa)")

    for axis in axes:
        axis.add_patch(
            Circle(
                (settings.cylinder_center_x, settings.cylinder_center_y),
                settings.cylinder_radius,
                facecolor="0.35",
                edgecolor="black",
                zorder=5,
            )
        )
        axis.plot(
            beam_x,
            np.full_like(beam_x, settings.beam_root_y),
            color="white",
            linestyle="--",
            linewidth=1.0,
            label="Undeformed beam",
            zorder=5,
        )
        axis.plot(
            beam_x,
            displayed_beam_y,
            color="black",
            linewidth=2.5,
            label="Deformed beam (display-scaled)",
            zorder=6,
        )
        axis.set(xlim=(0.0, settings.width), ylim=(0.0, settings.height))
        axis.set_xlabel("x (m)")
        axis.set_ylabel("y (m)")
        axis.set_aspect("equal", adjustable="box")
    axes[1].legend(loc="upper right", fontsize="small")
    return figure


def _draw_history(history: tuple[FSIStep, ...], figure=None):
    """Draw beam displacement and velocity against iteration number."""
    import matplotlib.pyplot as plt

    if figure is None:
        figure, axes = plt.subplots(1, 2, figsize=(10, 4), constrained_layout=True)
    else:
        figure.clear()
        axes = figure.subplots(1, 2)

    iterations = np.asarray([item.step for item in history])
    tip_displacement = np.asarray(
        [item.beam_tip_displacement for item in history]
    )
    tip_velocity = np.asarray([item.beam_tip_velocity for item in history])
    axes[0].plot(iterations, tip_displacement, color="tab:blue")
    axes[0].set(
        title="Beam tip displacement", xlabel="Iteration", ylabel="y (m)"
    )
    axes[1].plot(iterations, tip_velocity, color="tab:orange")
    axes[1].set(
        title="Beam tip velocity", xlabel="Iteration", ylabel="v (m/s)"
    )
    return figure


def plot_fsi_result(
    result: FSIResult,
    output_directory: str | Path,
    *,
    show: bool = False,
) -> dict[str, Path]:
    """Save speed/pressure and beam-history plots for a completed FSI run.

    The returned mapping contains ``fields`` and ``history`` PNG paths.
    Figures are closed after saving; with ``show=True`` they are displayed
    before being closed. The input result is not modified.
    """
    if not isinstance(result, FSIResult):
        raise TypeError("result must be an FSIResult")
    if not isinstance(show, bool):
        raise TypeError("show must be a bool")
    if not result.history:
        raise ValueError("result must contain at least one completed step")

    import matplotlib.pyplot as plt

    output_path = Path(output_directory)
    output_path.mkdir(parents=True, exist_ok=True)
    fields_figure = _draw_fields(
        result.settings,
        result.u,
        result.v,
        result.pressure,
        result.beam_x,
        result.beam_y,
    )
    history_figure = _draw_history(result.history)
    fields_path = output_path / "fsi_fields.png"
    history_path = output_path / "fsi_history.png"
    fields_figure.savefig(fields_path, dpi=160)
    history_figure.savefig(history_path, dpi=160)

    if show:
        plt.show()
    plt.close(fields_figure)
    plt.close(history_figure)
    return {"fields": fields_path, "history": history_path}


class LiveFSIPlotter:
    """Refresh the same two figures as :func:`plot_fsi_result` every step."""

    def __init__(
        self, settings: FSISettings, output_directory: str | Path
    ) -> None:
        import matplotlib.pyplot as plt

        if plt.get_backend().lower() in {"agg", "pdf", "ps", "svg", "cairo", "template"}:
            raise RuntimeError(
                "live visualization requires an interactive Matplotlib backend; "
                "use --mode save for headless runs"
            )
        self._plt = plt
        self._settings = settings
        self._output_directory = Path(output_directory)
        self._output_directory.mkdir(parents=True, exist_ok=True)
        self._history: list[FSIStep] = []

        initial_u = np.zeros((settings.ny, settings.nx + 1), dtype=np.float64)
        initial_v = np.zeros((settings.ny + 1, settings.nx), dtype=np.float64)
        initial_pressure = np.zeros((settings.ny, settings.nx), dtype=np.float64)
        beam_x = settings.beam_root_x + np.linspace(
            0.0, settings.beam_length, settings.beam_elements + 1
        )
        beam_y = np.full_like(beam_x, settings.beam_root_y)
        self._fields_figure = _draw_fields(
            settings, initial_u, initial_v, initial_pressure, beam_x, beam_y
        )
        self._history_figure = _draw_history(())
        plt.ion()
        plt.show(block=False)

    def __call__(
        self,
        diagnostics: FSIStep,
        u: FloatArray,
        v: FloatArray,
        pressure: FloatArray,
        beam_x: FloatArray,
        beam_y: FloatArray,
    ) -> None:
        """Refresh both shared plot layouts with one completed solver step."""
        self._history.append(diagnostics)
        self._fields_figure = _draw_fields(
            self._settings,
            u,
            v,
            pressure,
            beam_x,
            beam_y,
            figure=self._fields_figure,
        )
        self._history_figure = _draw_history(
            tuple(self._history), figure=self._history_figure
        )
        self._fields_figure.canvas.draw_idle()
        self._history_figure.canvas.draw_idle()
        self._plt.pause(0.001)

    def finish(self, *, show: bool = True) -> dict[str, Path]:
        """Save the same final PNGs as save mode and optionally leave them open."""
        fields_path = self._output_directory / "fsi_fields.png"
        history_path = self._output_directory / "fsi_history.png"
        self._fields_figure.savefig(fields_path, dpi=160)
        self._history_figure.savefig(history_path, dpi=160)
        self._plt.ioff()
        if show:
            self._plt.show()
        self._plt.close(self._fields_figure)
        self._plt.close(self._history_figure)
        return {"fields": fields_path, "history": history_path}
