from dataclasses import replace

import numpy as np
import pytest

from fvm3d import (
    FiniteWingSettings,
    FiniteWingSolver,
    FiniteWingTransientSettings,
    LiveFiniteWingPlotter,
    plot_finite_wing_result,
)
from fvm3d.visualization import _integrate_wake_streamlines, _vorticity_x


def _ignore_matplotlib_call(*args: object, **kwargs: object) -> None:
    _ = args, kwargs


def _small_settings(**overrides) -> FiniteWingSettings:
    values = {
        "length_x": 3.0,
        "length_y": 2.0,
        "length_z": 2.0,
        "nx": 12,
        "ny": 8,
        "nz": 8,
        "wing_leading_edge_x": 0.75,
        "wing_chord": 0.75,
        "wing_span": 1.0,
        "wing_thickness": 0.5,
        "pseudo_time_step_cap": 0.001,
        "minimum_pseudo_time_step": 1e-10,
        "max_iterations": 1,
        "max_pressure_iterations": 500,
    }
    values.update(overrides)
    return FiniteWingSettings(**values)


def test_inlet_speed_and_component_inputs_resolve_from_angle_of_attack() -> None:
    by_speed = FiniteWingSettings(angle_of_attack_degrees=10.0, inlet_speed=2.0)
    by_x = FiniteWingSettings(
        angle_of_attack_degrees=10.0,
        inlet_speed=None,
        inlet_velocity_x=by_speed.inlet_velocity[0],
    )
    by_y = FiniteWingSettings(
        angle_of_attack_degrees=10.0,
        inlet_speed=None,
        inlet_velocity_y=by_speed.inlet_velocity[1],
    )

    assert by_speed.inlet_velocity == pytest.approx(by_x.inlet_velocity)
    assert by_speed.inlet_velocity == pytest.approx(by_y.inlet_velocity)
    assert by_speed.inlet_velocity[1] < 0.0
    assert by_speed.reynolds_number == pytest.approx(2000.0)


def test_settings_require_one_velocity_input_and_supported_angle() -> None:
    with pytest.raises(ValueError, match="exactly one"):
        FiniteWingSettings(
            inlet_speed=1.0,
            inlet_velocity_x=1.0,
        )
    with pytest.raises(ValueError, match="between -5 and 20"):
        FiniteWingSettings(angle_of_attack_degrees=21.0)
    with pytest.raises(ValueError, match="cannot determine speed"):
        FiniteWingSettings(
            angle_of_attack_degrees=0.0,
            inlet_speed=None,
            inlet_velocity_y=0.2,
        )


def test_short_finite_wing_run_returns_finite_fields_and_projects_divergence() -> None:
    result = FiniteWingSolver(_small_settings()).run()

    assert result.iterations == 1
    assert result.velocity_x.shape == (8, 12, 8)
    assert result.velocity_y.shape == (8, 12, 8)
    assert result.velocity_z.shape == (8, 12, 8)
    assert result.pressure.shape == (8, 12, 8)
    assert result.solid_mask.shape == (8, 12, 8)
    assert np.any(result.solid_mask)
    assert np.all(np.isfinite(result.velocity_x))
    assert np.all(np.isfinite(result.velocity_y))
    assert np.all(np.isfinite(result.velocity_z))
    assert np.all(np.isfinite(result.pressure))
    assert result.history[0].max_divergence < 1e-7


def test_finite_wing_run_keeps_velocity_bounded_over_multiple_iterations() -> None:
    result = FiniteWingSolver(
        _small_settings(max_iterations=20, pseudo_time_step_cap=0.001)
    ).run()

    assert result.iterations == 20
    assert max(step.max_speed for step in result.history) < 2.0
    assert max(step.max_divergence for step in result.history) < 1e-6


def test_downstream_vorticity_resolves_counter_rotating_wingtip_cores() -> None:
    settings = _small_settings(max_iterations=20)
    result = FiniteWingSolver(settings).run()
    trailing_edge = settings.wing_leading_edge_x + settings.wing_chord
    slice_index = int(
        np.argmin(
            np.abs(
                result.x_centers
                - (trailing_edge + 0.25 * settings.wing_chord)
            )
        )
    )

    downstream_vorticity = _vorticity_x(result)[:, slice_index, :]

    assert np.min(downstream_vorticity) < 0.0
    assert np.max(downstream_vorticity) > 0.0


def test_observer_receives_each_steady_iteration_snapshot() -> None:
    observed = []
    settings = _small_settings(max_iterations=3)

    result = FiniteWingSolver(settings).run(
        observer=lambda diagnostics, snapshot: observed.append(
            (diagnostics, snapshot.iterations, snapshot.velocity_x.copy())
        )
    )

    assert result.iterations == 3
    assert [entry[0].iteration for entry in observed] == [1, 2, 3]
    assert [entry[1] for entry in observed] == [1, 2, 3]
    assert observed[0][2].shape == result.velocity_x.shape


def test_transient_angle_ramp_reaches_configured_physical_end_time() -> None:
    settings = _small_settings(angle_of_attack_degrees=0.0)
    transient = FiniteWingTransientSettings(
        end_time=0.02,
        time_step_cap=0.005,
        outlet_sponge_length=0.75,
        angle_of_attack_schedule=((0.0, 0.0), (0.01, 1.0), (0.02, 2.0)),
    )
    observed = []

    result = FiniteWingSolver(settings).run_transient(
        transient,
        observer=lambda diagnostics, snapshot: observed.append(
            (diagnostics, snapshot.physical_time, snapshot.angle_of_attack_degrees)
        ),
    )

    assert result.iterations == 4
    assert result.physical_time == pytest.approx(0.02)
    assert result.angle_of_attack_degrees == pytest.approx(2.0)
    assert observed[0][0].time == pytest.approx(0.005)
    assert observed[0][0].angle_of_attack_degrees == pytest.approx(0.5)
    assert observed[-1][1] == pytest.approx(0.02)
    assert observed[-1][2] == pytest.approx(2.0)
    assert max(step.max_divergence for step in result.history) < 1e-7


def test_transient_schedule_must_cover_end_time_and_match_initial_angle() -> None:
    with pytest.raises(ValueError, match="must cover"):
        FiniteWingTransientSettings(
            end_time=2.0,
            angle_of_attack_schedule=((0.0, 0.0), (1.0, 1.0)),
        )

    settings = _small_settings(angle_of_attack_degrees=1.0)
    transient = FiniteWingTransientSettings(
        end_time=1.0,
        angle_of_attack_schedule=((0.0, 0.0), (1.0, 1.0)),
    )
    with pytest.raises(ValueError, match="must match"):
        FiniteWingSolver(settings).run_transient(transient)


def test_visualization_saves_all_three_flow_plots(tmp_path) -> None:
    result = FiniteWingSolver(_small_settings()).run()

    plots = plot_finite_wing_result(result, tmp_path)

    assert set(plots) == {"midspan", "tip_vorticity", "streamlines"}
    assert plots["midspan"].name == "finite_wing_midspan.png"
    assert plots["tip_vorticity"].name == "finite_wing_tip_vorticity.png"
    assert plots["streamlines"].name == "finite_wing_3d_streamlines.png"
    assert all(path.is_file() and path.stat().st_size > 0 for path in plots.values())


def test_3d_wake_streamlines_follow_uniform_flow_downstream() -> None:
    result = FiniteWingSolver(_small_settings()).run()
    uniform_flow = replace(
        result,
        velocity_x=np.ones_like(result.velocity_x),
        velocity_y=np.zeros_like(result.velocity_y),
        velocity_z=np.zeros_like(result.velocity_z),
        solid_mask=np.zeros_like(result.solid_mask),
    )

    streamlines = _integrate_wake_streamlines(uniform_flow)

    assert streamlines
    for path in streamlines:
        assert path.shape[1] == 3
        assert np.all(np.diff(path[:, 0]) > 0.0)
        assert path[-1, 0] == pytest.approx(result.x_centers[-1])
        assert np.allclose(path[:, 1], path[0, 1])
        assert np.allclose(path[:, 2], path[0, 2])


def test_wake_streamlines_do_not_pass_through_the_wing() -> None:
    result = FiniteWingSolver(_small_settings(max_iterations=10)).run()

    streamlines = _integrate_wake_streamlines(result)

    for path in streamlines:
        x_indices = np.abs(
            result.x_centers[None, :] - path[:, 0, None]
        ).argmin(axis=1)
        y_indices = np.abs(
            result.y_centers[None, :] - path[:, 1, None]
        ).argmin(axis=1)
        z_indices = np.abs(
            result.z_centers[None, :] - path[:, 2, None]
        ).argmin(axis=1)
        assert not np.any(result.solid_mask[y_indices, x_indices, z_indices])


def test_live_plotter_updates_and_saves_all_shared_views(tmp_path, monkeypatch) -> None:
    import matplotlib.pyplot as plt

    monkeypatch.setattr(plt, "get_backend", lambda: "TkAgg")
    monkeypatch.setattr(plt, "show", _ignore_matplotlib_call)
    monkeypatch.setattr(plt, "pause", _ignore_matplotlib_call)
    settings = _small_settings(max_iterations=2)
    plotter = LiveFiniteWingPlotter(settings, tmp_path)

    result = FiniteWingSolver(settings).run(observer=plotter)
    plots = plotter.finish(result, show=False)

    assert set(plots) == {"midspan", "tip_vorticity", "streamlines"}
    assert all(path.is_file() and path.stat().st_size > 0 for path in plots.values())
