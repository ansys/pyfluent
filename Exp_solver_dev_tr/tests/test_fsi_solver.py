from unittest.mock import Mock

import numpy as np
import pytest

from fsi import FSISettings, FSISolver, LiveFSIPlotter, plot_fsi_result


def _small_settings(**overrides) -> FSISettings:
    values = {
        "nx": 40,
        "ny": 12,
        "beam_elements": 6,
        "time_step": 0.0005,
        "max_steps": 3,
    }
    values.update(overrides)
    return FSISettings(**values)


def test_fsi_settings_reject_invalid_mesh_and_time_step() -> None:
    with pytest.raises(ValueError, match="nx"):
        FSISettings(nx=3)
    with pytest.raises(ValueError, match="time_step"):
        FSISettings(time_step=0.0)


def test_short_channel_beam_run_returns_finite_mac_fields_and_fixed_root() -> None:
    result = FSISolver(_small_settings()).run()

    assert result.steps == 3
    assert result.final_time == pytest.approx(sum(item.time_step for item in result.history))
    assert result.converged
    assert all(item.converged for item in result.history)
    assert [item.time for item in result.history] == pytest.approx(
        np.cumsum([item.time_step for item in result.history])
    )
    assert all(
        item.coupling_residual <= result.settings.coupling_tolerance
        for item in result.history
    )
    assert result.u.shape == (12, 41)
    assert result.v.shape == (13, 40)
    assert result.pressure.shape == (12, 40)
    assert result.beam_x.shape == (7,)
    assert result.beam_y[0] == pytest.approx(result.settings.beam_root_y)
    assert result.beam_y[-1] == pytest.approx(
        result.settings.beam_root_y + result.history[-1].beam_tip_displacement
    )
    assert np.all(np.isfinite(result.u))
    assert np.all(np.isfinite(result.v))
    assert np.all(np.isfinite(result.pressure))
    assert np.all(np.isfinite(result.beam_y))
    assert all(item.time_step <= result.settings.time_step for item in result.history)
    assert all(item.max_divergence < 1e-8 for item in result.history)


def test_step_observer_gets_copied_fluid_fields() -> None:
    observed_steps = []

    def observe(diagnostics, u, v, pressure, beam_x, beam_y) -> None:
        observed_steps.append(diagnostics.step)
        u.fill(999.0)
        v.fill(999.0)
        pressure.fill(999.0)
        beam_x.fill(999.0)
        beam_y.fill(999.0)

    result = FSISolver(_small_settings(max_steps=2)).run(observer=observe)

    assert observed_steps == [1, 2]
    assert np.max(result.u) < 999.0
    assert np.max(result.v) < 999.0
    assert not np.all(result.pressure == 999.0)
    assert result.beam_y[0] != 999.0


def test_end_time_clamps_last_step_and_reports_physical_time() -> None:
    result = FSISolver(
        _small_settings(max_steps=None, end_time=0.0007)
    ).run()

    assert result.steps == 2
    assert result.final_time == pytest.approx(0.0007)
    assert result.history[-1].time_step == pytest.approx(0.0002)
    assert result.history[-1].time == pytest.approx(0.0007)
    assert result.termination_reason == "final_time_reached"
    assert result.converged


def test_run_stops_at_first_of_step_and_end_time_limits() -> None:
    result = FSISolver(
        _small_settings(max_steps=1, end_time=0.001)
    ).run()

    assert result.steps == 1
    assert result.final_time < 0.001
    assert result.termination_reason == "maximum_steps_reached"
    assert result.converged


def test_nonconverged_time_step_stops_with_explicit_status() -> None:
    result = FSISolver(
        _small_settings(max_steps=3, max_inner_iterations_per_time_step=1)
    ).run()

    assert result.steps == 1
    assert not result.converged
    assert result.termination_reason == "time_step_not_converged"
    assert not result.history[0].converged
    assert result.history[0].inner_iterations == 1


def test_visualization_saves_field_and_beam_history_plots(tmp_path) -> None:
    result = FSISolver(_small_settings(max_steps=2)).run()

    plots = plot_fsi_result(result, tmp_path)

    assert set(plots) == {"fields", "history"}
    assert plots["fields"].name == "fsi_fields.png"
    assert plots["history"].name == "fsi_history.png"
    assert all(path.is_file() and path.stat().st_size > 0 for path in plots.values())


def test_live_plotter_refreshes_each_iteration_and_saves_final_view(
    tmp_path, monkeypatch
) -> None:
    import matplotlib.pyplot as plt

    pauses = []
    monkeypatch.setattr(plt, "get_backend", lambda: "TkAgg")
    monkeypatch.setattr(plt, "pause", lambda interval: pauses.append(interval))
    monkeypatch.setattr(plt, "show", Mock())
    settings = _small_settings(max_steps=2)
    live_plotter = LiveFSIPlotter(settings, tmp_path)

    FSISolver(settings).run(observer=live_plotter)
    plots = live_plotter.finish(show=False)

    assert pauses == [0.001, 0.001]
    assert set(plots) == {"fields", "history"}
    assert plots["fields"].name == "fsi_fields.png"
    assert plots["history"].name == "fsi_history.png"
    assert all(path.is_file() and path.stat().st_size > 0 for path in plots.values())


def test_default_case_remains_finite_during_initial_transient() -> None:
    result = FSISolver(FSISettings(max_steps=20)).run()

    assert all(np.isfinite(item.max_speed) for item in result.history)
    assert all(np.isfinite(item.max_divergence) for item in result.history)
    assert max(item.max_speed for item in result.history) < 5.0
    assert max(abs(item.beam_tip_displacement) for item in result.history) < 0.01
