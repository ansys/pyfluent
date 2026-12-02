from unittest.mock import Mock

import numpy as np
import pytest

from heat_transfer import (
    HeatSettings,
    HeatSolver,
    LiveHeatPlotter,
    plot_heat_result,
)


def test_equal_edge_temperatures_produce_uniform_plate_temperature() -> None:
    result = HeatSolver(
        HeatSettings(
            nx=8,
            ny=6,
            left_temperature_c=25.0,
            right_temperature_c=25.0,
            bottom_temperature_c=25.0,
            top_temperature_c=25.0,
        )
    ).run()

    assert np.allclose(result.temperature_c, 25.0)
    assert np.allclose(result.heat_flux_x, 0.0)
    assert np.allclose(result.heat_flux_y, 0.0)


def test_opposing_fixed_temperatures_and_insulated_edges_give_linear_profile() -> None:
    result = HeatSolver(
        HeatSettings(
            width=2.0,
            height=1.0,
            nx=20,
            ny=8,
            thermal_conductivity=5.0,
            left_temperature_c=100.0,
            right_temperature_c=0.0,
            bottom_temperature_c=None,
            top_temperature_c=None,
            residual_tolerance=1e-12,
        )
    ).run()
    expected_temperature = 100.0 * (1.0 - result.x_centers / 2.0)

    assert np.allclose(result.temperature_c, expected_temperature[None, :])
    assert np.allclose(result.heat_flux_x, 250.0)
    assert np.allclose(result.heat_flux_y, 0.0)


def test_hot_top_case_obeys_temperature_bounds_and_left_right_symmetry() -> None:
    result = HeatSolver(
        HeatSettings(nx=16, ny=12, top_temperature_c=100.0)
    ).run()

    assert np.all(np.isfinite(result.temperature_c))
    assert result.temperature_c.min() >= 0.0
    assert result.temperature_c.max() <= 100.0
    assert np.allclose(result.temperature_c, result.temperature_c[:, ::-1])


def test_convection_flag_off_ignores_convection_inputs() -> None:
    insulated = HeatSolver(
        HeatSettings(
            nx=12,
            ny=10,
            left_temperature_c=None,
            right_temperature_c=None,
            bottom_temperature_c=0.0,
            top_temperature_c=100.0,
        )
    ).run()
    disabled_with_inputs = HeatSolver(
        HeatSettings(
            nx=12,
            ny=10,
            left_temperature_c=None,
            right_temperature_c=None,
            bottom_temperature_c=0.0,
            top_temperature_c=100.0,
            convection_enabled=False,
            convection_heat_transfer_coefficient_w_m2_k=250.0,
            ambient_temperature_c=20.0,
        )
    ).run()

    assert np.array_equal(insulated.temperature_c, disabled_with_inputs.temperature_c)


def test_enabled_surface_convection_changes_the_temperature_field() -> None:
    conduction_only = HeatSolver(
        HeatSettings(
            nx=12,
            ny=10,
            left_temperature_c=None,
            right_temperature_c=None,
            bottom_temperature_c=0.0,
            top_temperature_c=100.0,
        )
    ).run()
    with_convection = HeatSolver(
        HeatSettings(
            nx=12,
            ny=10,
            left_temperature_c=None,
            right_temperature_c=None,
            bottom_temperature_c=0.0,
            top_temperature_c=100.0,
            convection_enabled=True,
            convection_heat_transfer_coefficient_w_m2_k=25.0,
            ambient_temperature_c=20.0,
        )
    ).run()

    assert with_convection.converged
    assert np.max(
        np.abs(with_convection.temperature_c - conduction_only.temperature_c)
    ) > 1e-2
    assert with_convection.temperature_c.min() >= 0.0
    assert with_convection.temperature_c.max() <= 100.0


def test_convection_with_ambient_only_boundaries_reaches_ambient_temperature() -> None:
    result = HeatSolver(
        HeatSettings(
            nx=8,
            ny=6,
            left_temperature_c=None,
            right_temperature_c=None,
            bottom_temperature_c=None,
            top_temperature_c=None,
            convection_enabled=True,
            convection_heat_transfer_coefficient_w_m2_k=15.0,
            ambient_temperature_c=22.0,
        )
    ).run()

    assert result.converged
    assert np.allclose(result.temperature_c, 22.0)


def test_settings_reject_invalid_mesh_and_all_insulated_boundaries() -> None:
    with pytest.raises(ValueError, match="nx"):
        HeatSettings(nx=1)
    with pytest.raises(ValueError, match="at least one edge"):
        HeatSettings(
            left_temperature_c=None,
            right_temperature_c=None,
            bottom_temperature_c=None,
            top_temperature_c=None,
        )
    with pytest.raises(ValueError, match="heat_transfer_coefficient"):
        HeatSettings(
            convection_enabled=True,
            convection_heat_transfer_coefficient_w_m2_k=None,
            ambient_temperature_c=20.0,
        )
    with pytest.raises(ValueError, match="without a prescribed temperature"):
        HeatSettings(
            convection_enabled=True,
            convection_heat_transfer_coefficient_w_m2_k=10.0,
            ambient_temperature_c=20.0,
        )


def test_visualization_saves_temperature_and_heat_flux_plot(tmp_path) -> None:
    result = HeatSolver(HeatSettings(nx=8, ny=8)).run()

    plot_path = plot_heat_result(result, tmp_path)

    assert plot_path.name == "heat_plate.png"
    assert plot_path.is_file()
    assert plot_path.stat().st_size > 0


def test_iteration_observer_receives_copied_progressive_fields() -> None:
    observed_iterations = []
    temperatures = []

    def observe(diagnostics, result) -> None:
        observed_iterations.append(diagnostics.iteration)
        temperatures.append(result.temperature_c.copy())
        result.temperature_c.fill(-999.0)

    result = HeatSolver(HeatSettings(nx=10, ny=10)).run(observer=observe)

    assert observed_iterations == list(range(1, result.iterations + 1))
    assert result.converged
    assert np.all(result.temperature_c >= 0.0)
    assert not np.allclose(temperatures[0], temperatures[-1])


def test_iteration_cap_is_reported_as_nonconvergence() -> None:
    result = HeatSolver(
        HeatSettings(nx=8, ny=8, max_iterations=1)
    ).run()

    assert result.iterations == 1
    assert not result.converged
    assert result.relative_residual > result.settings.residual_tolerance


def test_live_plotter_refreshes_each_iteration_and_saves_final_view(
    tmp_path, monkeypatch
) -> None:
    import matplotlib.pyplot as plt

    pauses = []
    monkeypatch.setattr(plt, "get_backend", lambda: "TkAgg")
    monkeypatch.setattr(plt, "pause", lambda interval: pauses.append(interval))
    monkeypatch.setattr(plt, "show", Mock())
    settings = HeatSettings(nx=8, ny=8)
    live_plotter = LiveHeatPlotter(settings, tmp_path)

    result = HeatSolver(settings).run(observer=live_plotter)
    plot_path = live_plotter.finish(result, show=False)

    assert pauses == [0.001] * result.iterations
    assert plot_path.name == "heat_plate.png"
    assert plot_path.is_file() and plot_path.stat().st_size > 0
