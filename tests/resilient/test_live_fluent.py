# Copyright (C) 2021 - 2026 Synopsys, Inc. and ANSYS, Inc. All rights reserved.
# SPDX-License-Identifier: MIT
#
#
# Permission is hereby granted, free of charge, to any person obtaining a copy
# of this software and associated documentation files (the "Software"), to deal
# in the Software without restriction, including without limitation the rights
# to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
# copies of the Software, and to permit persons to whom the Software is
# furnished to do so, subject to the following conditions:
#
# The above copyright notice and this permission notice shall be included in all
# copies or substantial portions of the Software.
#
# THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
# IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
# FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
# AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
# LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
# OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
# SOFTWARE.

"""Resilient mode against a live Fluent solver, standalone or in a container."""

import contextlib
from pathlib import Path
import subprocess
import sys
import threading
import time
import warnings

import pytest

import ansys.fluent.core as pyfluent
from ansys.fluent.core import examples
from ansys.fluent.core.connectivity.fluent_connection import _pid_exists
from ansys.fluent.core.resilient import (
    CheckpointConfig,
    EventKind,
    FailoverError,
    PoolConfig,
    ResilientConfig,
    ResilientFailoverWarning,
    _enable_on_new_session,
)
from ansys.fluent.core.resilient.telemetry import OpenTelemetryBridge

pytestmark = pytest.mark.resilient


def _checkpoints(tmp_path):
    """Write checkpoints to ``tmp_path``, or, in a container, to its working folder.

    A container can only write inside itself; its working folder is the mounted
    host folder, which standby containers mount too.
    """
    if pyfluent.config.launch_fluent_container:
        return CheckpointConfig()
    return CheckpointConfig(directory=tmp_path)


def _client_path(checkpoint) -> Path:
    """Return where the client sees the case file of ``checkpoint``."""
    path = Path(checkpoint.path)
    if pyfluent.config.launch_fluent_container:
        return Path(pyfluent.config.container_mount_source) / path.name
    return path


def _read_elbow_case(solver):
    """Read the example case into ``solver``."""
    case = examples.download_file("mixing_elbow.cas.h5", "pyfluent/mixing_elbow")
    solver.settings.file.read_case(file_name=case)


def _start_elbow_session(solver, tmp_path, **options):
    """Read the example case, enable resilient mode with ``options``, and return events.

    The case is read before resilient mode is enabled, so the journal does not
    record the read; instead, enabling writes an "enabled" checkpoint of the
    loaded case. These tests need no standby; use
    :func:`_start_pooled_elbow_session` for tests that need one.
    """
    _read_elbow_case(solver)
    _enable_on_new_session(
        solver,
        ResilientConfig(checkpoint=_checkpoints(tmp_path), **options),
        launched=True,
    )
    events = []
    solver.resilient.on_event(events.append)
    return events


def _start_pooled_elbow_session(solver, tmp_path):
    """Enable resilient mode with a standby pool, read the example case, return events.

    Resilient mode is enabled first, so the journal records the case read and a
    standby can replay it. Reading the case first would leave the standby with
    no case, and a later write to it would fail.
    """
    _enable_on_new_session(
        solver,
        ResilientConfig(checkpoint=_checkpoints(tmp_path), pool=PoolConfig(size=2)),
        launched=True,
    )
    events = []
    solver.resilient.on_event(events.append)
    _read_elbow_case(solver)
    return events


@pytest.fixture
def resilient_elbow(new_solver_session, tmp_path):
    solver = new_solver_session
    events = _start_elbow_session(solver, tmp_path)
    yield solver, events
    solver.resilient.disable()


@pytest.fixture
def resilient_elbow_without_bounds_check(new_solver_session, tmp_path):
    # Leaves the server to reject out-of-range values, rather than resilient mode.
    solver = new_solver_session
    events = _start_elbow_session(solver, tmp_path, check_bounds=False)
    yield solver, events
    solver.resilient.disable()


def _cold_inlet(solver):
    return pyfluent.solver.VelocityInlet(settings_source=solver, name="cold-inlet")


def _turbulent_intensity(solver):
    """Return the cold inlet's turbulent intensity, made active for writes."""
    turbulence = _cold_inlet(solver).turbulence
    turbulence.turbulence_specification = "Intensity and Hydraulic Diameter"
    return turbulence.turbulent_intensity


def _bounds_of(solver, setting):
    """Return the (low, high) range the server reports for ``setting``."""
    adapter = solver.resilient.adapter
    low, high = adapter.numeric_bounds(adapter.settings_service(solver), setting.path)
    assert low is not None and high is not None, "The server reports no bounds."
    return low, high


@pytest.mark.fluent_version(">=26.1")
def test_rejected_value_raises_the_original_error_unchanged(
    resilient_elbow_without_bounds_check,
):
    # Resilient mode never changes a value to make a rejected write succeed. The
    # bounds check is off here, so the server's own error is the one raised.
    solver, events = resilient_elbow_without_bounds_check
    turbulent_intensity = _turbulent_intensity(solver)
    before = turbulent_intensity()
    with pytest.raises(RuntimeError):
        turbulent_intensity.set_state(5.0)
    assert turbulent_intensity() == pytest.approx(before)
    assert events == []


@pytest.mark.fluent_version(">=26.1")
def test_writing_an_inactive_setting_raises(resilient_elbow):
    # The energy model is off, so the inlet temperature is inactive. Resilient
    # mode does not enable the model; the usual error is raised.
    solver, events = resilient_elbow
    energy = pyfluent.solver.Energy(settings_source=solver)
    energy.enabled = False
    with pytest.raises(RuntimeError, match="inactive"):
        _cold_inlet(solver).thermal.temperature.value = 293.15
    assert energy.enabled() is False


@pytest.mark.fluent_version(">=26.1")
def test_checkpoint_rollback_and_automatic_checkpoint(resilient_elbow):
    solver, _ = resilient_elbow
    resilient = solver.resilient
    # The case was read before resilient mode was enabled, so enabling wrote
    # the "enabled" checkpoint of that state.
    assert [c.name for c in resilient.checkpoints] == ["enabled"]
    pyfluent.solver.Initialization(settings_source=solver).hybrid_initialize()
    checkpoint = resilient.checkpoint("initialized")
    assert _client_path(checkpoint).is_file()
    pyfluent.solver.RunCalculation(settings_source=solver).iterate(iter_count=2)
    assert resilient.checkpoints[-1].name == "auto-iterate"
    # Rollback discards only the checkpoints written after the target.
    resilient.rollback("initialized")
    assert [c.name for c in resilient.checkpoints] == ["enabled", "initialized"]


@pytest.mark.fluent_version(">=26.1")
def test_failover_after_the_fluent_process_is_killed(new_solver_session, tmp_path):
    solver = new_solver_session
    # As resilient_mode=True does at launch. The standby is launched with the
    # same arguments as the active session.
    _enable_on_new_session(
        solver,
        ResilientConfig(
            checkpoint=_checkpoints(tmp_path),
            pool=PoolConfig(size=2),
        ),
        launched=True,
    )
    events = []
    solver.resilient.on_event(events.append)
    case = examples.download_file("mixing_elbow.cas.h5", "pyfluent/mixing_elbow")
    solver.settings.file.read_case(file_name=case)
    cold_inlet = _cold_inlet(solver)
    velocity = cold_inlet.momentum.velocity_magnitude
    turbulent_intensity = cold_inlet.turbulence.turbulent_intensity
    velocity.value = 0.5
    # The standby read the case and applied the write too.
    assert solver.resilient.wait_for_standbys(timeout=300)
    (standby,) = solver.resilient.pool.standbys
    standby_velocity = _cold_inlet(standby).momentum.velocity_magnitude
    assert standby_velocity.value() == pytest.approx(0.5)
    # On Windows, Fluent's cleanup script can report a failure even though it
    # killed Fluent.
    with contextlib.suppress(subprocess.CalledProcessError):
        solver.force_exit()
    # The next call fails over. A read is repeated on the standby.
    with pytest.warns(ResilientFailoverWarning):
        assert velocity.value() == pytest.approx(0.5)
    assert solver.resilient.active_session is standby
    assert EventKind.FAILOVER in [e.kind for e in events]
    # The standby now serves new writes.
    turbulent_intensity.set_state(0.1)
    assert turbulent_intensity() == pytest.approx(0.1)


@pytest.mark.fluent_version(">=26.1")
def test_solution_data_survives_the_fluent_process_being_killed(
    new_solver_session, tmp_path
):
    # Like the failover test, but with a solve: the standby runs the same solve,
    # so the session that takes over holds the solution, not just the settings.
    solver = new_solver_session
    _enable_on_new_session(
        solver,
        ResilientConfig(
            checkpoint=_checkpoints(tmp_path),
            pool=PoolConfig(size=2),
            # A solve is not repeated on a standby. The checkpoint written after
            # it is what brings the standby up to date.
            checkpoint_after_solve=True,
        ),
        launched=True,
    )
    case = examples.download_file("mixing_elbow.cas.h5", "pyfluent/mixing_elbow")
    solver.settings.file.read_case(file_name=case)
    turbulent_intensity = _cold_inlet(solver).turbulence.turbulent_intensity
    pyfluent.solver.Initialization(settings_source=solver).hybrid_initialize()
    pyfluent.solver.RunCalculation(settings_source=solver).iterate(iter_count=20)
    assert _data_is_valid(solver)
    assert solver.resilient.wait_for_standbys(timeout=600)
    (standby,) = solver.resilient.pool.standbys
    assert _data_is_valid(standby)

    # Kill Fluent, then trigger failover with a read on the main thread.
    # On Windows, Fluent's cleanup script can report a failure even though it
    # killed Fluent.
    with contextlib.suppress(subprocess.CalledProcessError):
        solver.force_exit()
    with pytest.warns(ResilientFailoverWarning):
        turbulent_intensity()
    # Services other than settings are reached through the session that is now
    # serving.
    assert solver.resilient.active_session is standby
    assert _data_is_valid(solver.resilient.active_session)


@pytest.mark.fluent_version(">=26.1")
def test_solution_data_survives_a_kill_during_iteration(new_solver_session, tmp_path):
    # Fluent is killed while it iterates. The interrupted solve is not repeated
    # on the standby, which takes over with the solution of the previous solve.
    solver = new_solver_session
    _enable_on_new_session(
        solver,
        ResilientConfig(
            # Start iterating at once, so that the kill lands during the solve
            # rather than during the automatic checkpoint before it.
            auto_checkpoint=False,
            checkpoint=_checkpoints(tmp_path),
            pool=PoolConfig(size=2),
            # The checkpoint after the first solve brings the standby up to date,
            # so that it holds the solution when the second solve is interrupted.
            checkpoint_after_solve=True,
        ),
        launched=True,
    )
    events = []
    solver.resilient.on_event(events.append)
    case = examples.download_file("mixing_elbow.cas.h5", "pyfluent/mixing_elbow")
    solver.settings.file.read_case(file_name=case)
    run_calculation = pyfluent.solver.RunCalculation(settings_source=solver)
    pyfluent.solver.Initialization(settings_source=solver).hybrid_initialize()
    run_calculation.iterate(iter_count=20)
    assert solver.resilient.wait_for_standbys(timeout=600)
    (standby,) = solver.resilient.pool.standbys
    assert _data_is_valid(standby)

    errors = []

    def long_solve():
        try:
            run_calculation.iterate(iter_count=5000)
        except Exception as err:  # noqa: BLE001
            errors.append(err)

    worker = threading.Thread(target=long_solve)
    worker.start()
    time.sleep(3)
    assert worker.is_alive(), "The solve ended before Fluent was killed."
    # On Windows, Fluent's cleanup script can report a failure even though it
    # killed Fluent.
    with contextlib.suppress(subprocess.CalledProcessError):
        solver.force_exit()
    worker.join(timeout=300)
    assert not worker.is_alive()

    # The solve failed over to the standby, raised its error, and was not
    # repeated there.
    (error,) = errors
    assert "not repeated" in " ".join(getattr(error, "__notes__", []))
    assert solver.resilient.active_session is standby
    assert solver.resilient.last_outcome.failed_over
    assert EventKind.FAILOVER in [e.kind for e in events]
    # The standby holds the solution of the first solve and serves new calls.
    assert _data_is_valid(standby)
    turbulent_intensity = _cold_inlet(solver).turbulence.turbulent_intensity
    turbulent_intensity.set_state(0.1)
    assert turbulent_intensity() == pytest.approx(0.1)


@pytest.mark.fluent_version(">=26.1")
def test_periodic_checkpoint_is_written_after_enough_operations(
    new_solver_session, tmp_path
):
    # With checkpoint_every_ops=2, a checkpoint is written once two operations
    # have been recorded since the newest one. This keeps the journal that a
    # failover replays short, even when no solve runs.
    solver = new_solver_session
    _enable_on_new_session(
        solver,
        ResilientConfig(checkpoint=_checkpoints(tmp_path), checkpoint_every_ops=2),
        launched=True,
    )
    try:
        case = examples.download_file("mixing_elbow.cas.h5", "pyfluent/mixing_elbow")
        solver.settings.file.read_case(file_name=case)
        velocity = _cold_inlet(solver).momentum.velocity_magnitude
        before = len(solver.resilient.checkpoints)
        for value in (0.4, 0.5, 0.6, 0.7):
            velocity.value = value
        periodic = [
            c
            for c in solver.resilient.checkpoints[before:]
            if c.name.startswith("periodic-")
        ]
        assert periodic, "No periodic checkpoint was written."
        assert _client_path(periodic[-1]).is_file()
    finally:
        solver.resilient.disable()


@pytest.mark.fluent_version(">=26.1")
def test_cold_restart_rebuilds_the_session_without_a_standby(
    new_solver_session, tmp_path
):
    # Without a pool, cold_restart=True starts a new session when the active one
    # is killed. The new session is rebuilt from the newest checkpoint and the
    # journal, so the write made before the kill is kept.
    solver = new_solver_session
    _enable_on_new_session(
        solver,
        ResilientConfig(checkpoint=_checkpoints(tmp_path), cold_restart=True),
        launched=True,
    )
    events = []
    solver.resilient.on_event(events.append)
    case = examples.download_file("mixing_elbow.cas.h5", "pyfluent/mixing_elbow")
    solver.settings.file.read_case(file_name=case)
    velocity = _cold_inlet(solver).momentum.velocity_magnitude
    velocity.value = 0.5
    # On Windows, Fluent's cleanup script can report a failure even though it
    # killed Fluent.
    with contextlib.suppress(subprocess.CalledProcessError):
        solver.force_exit()
    try:
        with pytest.warns(ResilientFailoverWarning):
            assert velocity.value() == pytest.approx(0.5)
        assert solver.resilient.active_session is not solver
        assert EventKind.FAILOVER in [e.kind for e in events]
        # The restarted session serves new writes.
        turbulent_intensity = _cold_inlet(solver).turbulence.turbulent_intensity
        turbulent_intensity.set_state(0.1)
        assert turbulent_intensity() == pytest.approx(0.1)
    finally:
        solver.resilient.disable()


@pytest.mark.fluent_version(">=26.1")
def test_out_of_range_write_is_refused_and_an_in_range_write_is_verified(
    resilient_elbow,
):
    # The bounds check refuses a value outside the server's range before it is
    # sent. An accepted value is read back, and no mismatch is reported.
    solver, events = resilient_elbow
    turbulent_intensity = _turbulent_intensity(solver)
    low, high = _bounds_of(solver, turbulent_intensity)
    before = turbulent_intensity()
    for refused in (low - 1, high + 1):
        with pytest.raises(ValueError, match="must be between"):
            turbulent_intensity.set_state(refused)
    assert turbulent_intensity() == pytest.approx(before)
    middle = (low + high) / 2
    turbulent_intensity.set_state(middle)
    assert turbulent_intensity() == pytest.approx(middle)
    assert EventKind.WRITE_MISMATCH not in [e.kind for e in events]


@pytest.mark.fluent_version(">=26.1")
@pytest.mark.skipif(
    sys.platform != "win32",
    reason="Only Windows reports a killed process as gone. On Linux, an unreaped "
    "killed child still looks like a running process.",
)
@pytest.mark.skipif(
    pyfluent.config.launch_fluent_container,
    reason="The process check sees only processes on this machine, not containers.",
)
def test_a_write_to_an_exited_process_fails_over_without_being_sent(
    new_solver_session, tmp_path
):
    # The process check runs before a write. A killed process is detected then,
    # so the write fails over at once and is not sent to a dead server.
    solver = new_solver_session
    events = _start_pooled_elbow_session(solver, tmp_path)
    velocity = _cold_inlet(solver).momentum.velocity_magnitude
    velocity.value = 0.5
    assert solver.resilient.wait_for_standbys(timeout=300)
    pid = _fluent_pid(solver)
    # On Windows, Fluent's cleanup script can report a failure even though it
    # killed Fluent.
    with contextlib.suppress(subprocess.CalledProcessError):
        solver.force_exit()
    # Diagnostic: if the process is still alive here, force_exit did not kill
    # it, so the write below is expected to succeed.
    assert not _pid_exists(pid), (
        f"Fluent process {pid} is still running after force_exit(). "
        "The kill did not happen, so the process check cannot be tested."
    )
    with pytest.warns(ResilientFailoverWarning), pytest.raises(ConnectionError) as info:
        velocity.value = 0.6
    assert "not repeated" in " ".join(getattr(info.value, "__notes__", []))
    kinds = [e.kind for e in events]
    assert EventKind.PROCESS_EXITED in kinds
    assert EventKind.FAILOVER in kinds
    # The write was not sent, so the standby still holds the value from before it.
    assert velocity.value() == pytest.approx(0.5)
    velocity.value = 0.6
    assert velocity.value() == pytest.approx(0.6)


def _in_memory_tracer():
    """Return a tracer that keeps its finished spans in memory, and the exporter."""
    pytest.importorskip("opentelemetry.sdk.trace")
    from opentelemetry.sdk.trace import TracerProvider
    from opentelemetry.sdk.trace.export import SimpleSpanProcessor
    from opentelemetry.sdk.trace.export.in_memory_span_exporter import (
        InMemorySpanExporter,
    )

    exporter = InMemorySpanExporter()
    provider = TracerProvider()
    provider.add_span_processor(SimpleSpanProcessor(exporter))
    return provider.get_tracer(__name__), exporter


@pytest.mark.fluent_version(">=26.1")
def test_failover_and_the_command_after_it_are_exported_as_spans(
    new_solver_session, tmp_path
):
    # The failover appears as a span. The command that runs on the standby
    # appears as a span with its transcript, and is not marked as failed over.
    tracer, exporter = _in_memory_tracer()
    solver = new_solver_session
    _start_pooled_elbow_session(solver, tmp_path)
    bridge = OpenTelemetryBridge(tracer=tracer)
    calls = []
    solver.resilient.on_call(bridge.on_call)
    solver.resilient.on_call(calls.append)
    solver.resilient.on_event(bridge.on_event)
    velocity = _cold_inlet(solver).momentum.velocity_magnitude
    velocity.value = 0.5
    assert solver.resilient.wait_for_standbys(timeout=300)
    # On Windows, Fluent's cleanup script can report a failure even though it
    # killed Fluent.
    with contextlib.suppress(subprocess.CalledProcessError):
        solver.force_exit()
    with pytest.warns(ResilientFailoverWarning):
        assert velocity.value() == pytest.approx(0.5)
    pyfluent.solver.Initialization(settings_source=solver).hybrid_initialize()
    pyfluent.solver.RunCalculation(settings_source=solver).iterate(iter_count=2)

    last = calls[-1]
    assert last.kind == "command"
    assert last.failed_over is False
    assert last.transcript
    spans = exporter.get_finished_spans()
    assert f"resilient.{EventKind.FAILOVER.value}" in [s.name for s in spans]
    assert any(s.attributes.get("fluent.failed_over") for s in spans)
    command = [s for s in spans if s.name == "fluent.command"][-1]
    assert command.attributes["fluent.failed_over"] is False
    assert any(e.name == "fluent.transcript" for e in command.events)


@pytest.mark.fluent_version(">=26.1")
def test_a_refused_write_and_a_successful_command_have_matching_span_status(
    resilient_elbow,
):
    # The bridge marks a refused write as an error span. A command that succeeds
    # gets no error status, and its end is not before its start.
    solver, _ = resilient_elbow
    tracer, exporter = _in_memory_tracer()
    from opentelemetry.trace import StatusCode

    solver.resilient.on_call(OpenTelemetryBridge(tracer=tracer).on_call)
    turbulent_intensity = _turbulent_intensity(solver)
    _, high = _bounds_of(solver, turbulent_intensity)
    with pytest.raises(ValueError):
        turbulent_intensity.set_state(high + 1)
    pyfluent.solver.Initialization(settings_source=solver).hybrid_initialize()

    spans = exporter.get_finished_spans()
    refused = [s for s in spans if s.name == "fluent.set"][-1]
    assert refused.status.status_code is StatusCode.ERROR
    assert "must be" in refused.status.description
    command = [s for s in spans if s.name == "fluent.command"][-1]
    assert command.status.status_code is StatusCode.UNSET
    assert command.end_time >= command.start_time


def _fluent_pid(solver) -> int:
    """Return the process ID of the Fluent process behind ``solver``."""
    return solver.connection_properties.fluent_host_pid


@pytest.mark.fluent_version(">=26.1")
def test_a_hung_server_fails_over_and_the_call_is_not_repeated(
    new_solver_session, tmp_path, monkeypatch
):
    # The Fluent process is suspended, so it stops answering but does not exit.
    # A command runs on a worker thread; once command_heartbeat seconds pass
    # without an answer, the health check fails and the session fails over.
    # The hung command is not repeated on the standby.
    psutil = pytest.importorskip("psutil")
    # Each health probe waits up to check_health_timeout seconds (100 s by
    # default) before it reports the server as not serving. Lowering it for this
    # test keeps the run short; monkeypatch restores the default afterwards.
    monkeypatch.setattr(pyfluent.config, "check_health_timeout", 10)
    solver = new_solver_session
    _enable_on_new_session(
        solver,
        ResilientConfig(
            # No automatic checkpoint: the only checkpoint is the explicit one
            # below, written while Fluent still answers.
            auto_checkpoint=False,
            checkpoint=_checkpoints(tmp_path),
            pool=PoolConfig(size=2),
            command_heartbeat=5,
        ),
        launched=True,
    )
    events = []
    solver.resilient.on_event(events.append)
    case = examples.download_file("mixing_elbow.cas.h5", "pyfluent/mixing_elbow")
    solver.settings.file.read_case(file_name=case)
    _cold_inlet(solver).momentum.velocity_magnitude.value = 0.5
    solver.resilient.checkpoint("before-hang")
    assert solver.resilient.wait_for_standbys(timeout=300)
    (standby,) = solver.resilient.pool.standbys

    process = psutil.Process(_fluent_pid(solver))
    process.suspend()
    outcome = {}

    def hung_call():
        try:
            pyfluent.solver.Initialization(settings_source=solver).hybrid_initialize()
        except BaseException as err:  # noqa: BLE001, B036
            # Recorded here and asserted on the test thread below.
            outcome["error"] = err

    # The call runs on its own thread so this test can never block forever. If
    # the failover itself waits on the suspended server, the wait below times out
    # and the kill in finally unblocks it.
    caller = threading.Thread(target=hung_call, daemon=True)
    # Detection takes about command_heartbeat seconds, plus one health probe in
    # the heartbeat and one more in the classifier, each up to 10 s with the
    # timeout above: roughly 25 s in total. The join allows several times that.
    # The failover warning is raised on the thread running the hung call, and
    # the failover can complete after the join returns, so warnings are recorded
    # for the whole test rather than only around the join.
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        try:
            caller.start()
            caller.join(timeout=120)
        finally:
            # The suspended process cannot exit on its own; end it so that the
            # test leaves nothing running, even when the call is still blocked.
            with contextlib.suppress(psutil.Error):
                process.kill()
            caller.join(timeout=60)

    assert any(
        issubclass(w.category, ResilientFailoverWarning) for w in caught
    ), "no ResilientFailoverWarning was raised for the hung server"
    assert not caller.is_alive(), "the hung call did not return after the kill"
    assert isinstance(outcome.get("error"), TimeoutError)
    assert "stopped responding" in str(outcome["error"])
    assert solver.resilient.active_session is standby
    assert EventKind.FAILOVER in [e.kind for e in events]
    # The standby holds the state from before the hung call.
    velocity = _cold_inlet(standby).momentum.velocity_magnitude
    assert velocity.value() == pytest.approx(0.5)


@pytest.mark.fluent_version(">=26.1")
def test_without_single_client_a_standby_needs_a_checkpoint_to_take_over(
    new_solver_session, tmp_path
):
    # single_client=False means another client may have changed the session, so
    # the journal alone cannot rebuild a standby. With no checkpoint written,
    # failover must refuse rather than hand over a session that may differ.
    solver = new_solver_session
    _enable_on_new_session(
        solver,
        ResilientConfig(
            auto_checkpoint=False,
            checkpoint=_checkpoints(tmp_path),
            pool=PoolConfig(size=2),
            single_client=False,
        ),
        launched=True,
    )
    try:
        case = examples.download_file("mixing_elbow.cas.h5", "pyfluent/mixing_elbow")
        solver.settings.file.read_case(file_name=case)
        velocity = _cold_inlet(solver).momentum.velocity_magnitude
        velocity.value = 0.5
        # On Windows, Fluent's cleanup script can report a failure even though
        # it killed Fluent.
        with contextlib.suppress(subprocess.CalledProcessError):
            solver.force_exit()
        with pytest.raises(FailoverError):
            velocity.value()
    finally:
        solver.resilient.disable()


@pytest.mark.fluent_version(">=26.1")
def test_without_single_client_a_checkpoint_lets_a_standby_take_over(
    new_solver_session, tmp_path
):
    # The same setup as above, but a checkpoint is written after the write. The
    # standby is rebuilt from that checkpoint, which is allowed even when other
    # clients may be connected.
    solver = new_solver_session
    _enable_on_new_session(
        solver,
        ResilientConfig(
            checkpoint=_checkpoints(tmp_path),
            pool=PoolConfig(size=2),
            single_client=False,
        ),
        launched=True,
    )
    case = examples.download_file("mixing_elbow.cas.h5", "pyfluent/mixing_elbow")
    solver.settings.file.read_case(file_name=case)
    velocity = _cold_inlet(solver).momentum.velocity_magnitude
    velocity.value = 0.5
    solver.resilient.checkpoint("before-kill")
    assert solver.resilient.wait_for_standbys(timeout=300)
    (standby,) = solver.resilient.pool.standbys
    # On Windows, Fluent's cleanup script can report a failure even though it
    # killed Fluent.
    with contextlib.suppress(subprocess.CalledProcessError):
        solver.force_exit()
    with pytest.warns(ResilientFailoverWarning):
        assert velocity.value() == pytest.approx(0.5)
    assert solver.resilient.active_session is standby


def _data_is_valid(solver) -> bool:
    """Whether the active session currently holds valid solution data."""
    # (data-valid?) is the scheme flag resilient mode itself uses to decide
    # whether a checkpoint includes data; it is defined in all supported Fluent
    # releases, unlike (iteration-data).
    return solver.scheme.eval("(data-valid?)") is True
