"""Static and live temperature/heat-flux plots for plate conduction runs."""

from __future__ import annotations

from pathlib import Path

import numpy as np

from .solver import HeatIteration, HeatResult, HeatSettings


def _temperature_limits(temperature: np.ndarray) -> tuple[float, float]:
    minimum = float(np.min(temperature))
    maximum = float(np.max(temperature))
    if minimum == maximum:
        padding = max(abs(minimum) * 1e-6, 1e-6)
        return minimum - padding, maximum + padding
    return minimum, maximum


def _draw_heat_plot(
    result: HeatResult,
    *,
    title: str,
    figure=None,
):
    """Create the shared temperature/heat-flux plot used by save and live modes."""
    import matplotlib.pyplot as plt

    settings = result.settings
    x_edges = np.linspace(0.0, settings.width, settings.nx + 1)
    y_edges = np.linspace(0.0, settings.height, settings.ny + 1)
    x_grid, y_grid = np.meshgrid(result.x_centers, result.y_centers)
    stride = max(1, min(settings.nx, settings.ny) // 15)
    limits = _temperature_limits(result.temperature_c)

    if figure is None:
        figure, axis = plt.subplots(figsize=(8, 6), constrained_layout=True)
    else:
        figure.clear()
        axis = figure.subplots()
    temperature_plot = axis.pcolormesh(
        x_edges,
        y_edges,
        result.temperature_c,
        shading="flat",
        cmap="inferno",
        vmin=limits[0],
        vmax=limits[1],
    )
    figure.colorbar(temperature_plot, ax=axis, label="Temperature (°C)")
    heat_flux_plot = axis.quiver(
        x_grid[::stride, ::stride],
        y_grid[::stride, ::stride],
        result.heat_flux_x[::stride, ::stride],
        result.heat_flux_y[::stride, ::stride],
        color="cyan",
        alpha=0.8,
        label="Heat flux",
    )
    axis.set(
        title=title,
        xlabel="x (m)",
        ylabel="y (m)",
        xlim=(0.0, settings.width),
        ylim=(0.0, settings.height),
    )
    axis.set_aspect("equal", adjustable="box")
    axis.legend(loc="upper right")
    return figure, temperature_plot, heat_flux_plot, axis


def _result_title(result: HeatResult) -> str:
    status = "converged" if result.converged else "iteration limit reached"
    model = (
        "conduction + surface convection"
        if result.settings.convection_enabled
        else "conduction only"
    )
    return (
        f"Steady temperature and heat flux ({model}; "
        f"{status} after {result.iterations} iterations)"
    )


def plot_heat_result(
    result: HeatResult,
    output_directory: str | Path,
    *,
    show: bool = False,
) -> Path:
    """Save a plate-temperature plot with heat-flux vectors.

    Returns the path to ``heat_plate.png``. The result is not modified.
    """
    if not isinstance(result, HeatResult):
        raise TypeError("result must be a HeatResult")
    if not isinstance(show, bool):
        raise TypeError("show must be a bool")

    import matplotlib.pyplot as plt

    figure, _, _, _ = _draw_heat_plot(result, title=_result_title(result))
    output_path = Path(output_directory)
    output_path.mkdir(parents=True, exist_ok=True)
    plot_path = output_path / "heat_plate.png"
    figure.savefig(plot_path, dpi=160)
    if show:
        plt.show()
    plt.close(figure)
    return plot_path


class LiveHeatPlotter:
    """Refresh the shared temperature/heat-flux plot after every iteration."""

    def __init__(
        self, settings: HeatSettings, output_directory: str | Path
    ) -> None:
        import matplotlib.pyplot as plt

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
        self._settings = settings
        self._output_directory = Path(output_directory)
        self._output_directory.mkdir(parents=True, exist_ok=True)
        self._stride = max(1, min(settings.nx, settings.ny) // 15)

        initial_temperature = np.full(
            (settings.ny, settings.nx),
            np.mean(
                [
                    value
                    for value in (
                        settings.left_temperature_c,
                        settings.right_temperature_c,
                        settings.bottom_temperature_c,
                        settings.top_temperature_c,
                    )
                    if value is not None
                ]
            ),
            dtype=np.float64,
        )
        dx = settings.width / settings.nx
        dy = settings.height / settings.ny
        initial_result = HeatResult(
            temperature_c=initial_temperature,
            heat_flux_x=np.zeros_like(initial_temperature),
            heat_flux_y=np.zeros_like(initial_temperature),
            x_centers=(np.arange(settings.nx, dtype=np.float64) + 0.5) * dx,
            y_centers=(np.arange(settings.ny, dtype=np.float64) + 0.5) * dy,
            settings=settings,
            iterations=0,
            relative_residual=float("inf"),
            converged=False,
        )
        (
            self._figure,
            self._temperature_plot,
            self._heat_flux_plot,
            self._axis,
        ) = _draw_heat_plot(initial_result, title="Initial temperature guess")
        plt.ion()
        plt.show(block=False)

    def __call__(self, diagnostics: HeatIteration, result: HeatResult) -> None:
        """Update live temperature and heat-flux artists for one iteration."""
        self._temperature_plot.set_array(result.temperature_c.ravel())
        self._temperature_plot.set_clim(*_temperature_limits(result.temperature_c))
        stride = self._stride
        self._heat_flux_plot.set_UVC(
            result.heat_flux_x[::stride, ::stride],
            result.heat_flux_y[::stride, ::stride],
        )
        self._axis.set_title(
            f"{'Conduction + surface convection' if self._settings.convection_enabled else 'Conduction only'} | "
            f"iteration {diagnostics.iteration} | "
            f"relative residual {diagnostics.relative_residual:.3g}"
        )
        self._figure.canvas.draw_idle()
        self._plt.pause(0.001)

    def finish(self, result: HeatResult, *, show: bool = True) -> Path:
        """Save the final live view and optionally leave it open."""
        if not isinstance(result, HeatResult):
            raise TypeError("result must be a HeatResult")
        if not isinstance(show, bool):
            raise TypeError("show must be a bool")
        self._temperature_plot.set_array(result.temperature_c.ravel())
        self._temperature_plot.set_clim(*_temperature_limits(result.temperature_c))
        stride = self._stride
        self._heat_flux_plot.set_UVC(
            result.heat_flux_x[::stride, ::stride],
            result.heat_flux_y[::stride, ::stride],
        )
        self._axis.set_title(_result_title(result))
        path = self._output_directory / "heat_plate.png"
        self._figure.savefig(path, dpi=160)
        self._plt.ioff()
        if show:
            self._plt.show()
        self._plt.close(self._figure)
        return path
