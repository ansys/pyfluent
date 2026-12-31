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

"""Behavior of a resilient session, driven through its settings service."""

import sys
import time

from _resilient_fakes import FakeAdapter, FakeLeaf, FakeSession, service_of
import pytest

from ansys.fluent.core.resilient.engine import (
    CheckpointConfig,
    CheckpointError,
    EventKind,
    FailoverError,
    PoolConfig,
    ResilientConfig,
    ResilientError,
    ResilientFailoverWarning,
    ResilientSession,
    ResilientWarning,
    disable_resilient_mode,
    enable_resilient_mode,
    is_resilient,
)
from ansys.fluent.core.resilient.engine.controller import _same_value
from ansys.fluent.core.resilient.engine.interceptor import ResilientSettingsService

pytestmark = pytest.mark.resilient


def _enable(session=None, tmp_path=None, adapter=None, **config):
    session = session or FakeSession()
    if tmp_path is not None:
        config.setdefault("checkpoint", CheckpointConfig(directory=tmp_path))
    enable_resilient_mode(
        session,
        ResilientConfig(**config),
        adapter=adapter or FakeAdapter(),
        journal_complete=True,
    )
    events = []
    session.resilient.on_event(events.append)
    return session, events


def _set(session, path, value):
    session._settings_service.set_var(path, value)


def _checkpoint_names(session):
    return [c.name for c in session.resilient.checkpoints]


# -- enabling and disabling ----------------------------------------------------------


def test_enable_wraps_the_service_and_adds_the_session_api():
    session, _ = _enable()
    assert isinstance(session._settings_service, ResilientSettingsService)
    assert isinstance(session.resilient, ResilientSession)
    assert is_resilient(session)
    assert session.cache_invalidations == 1
    with pytest.raises(ResilientError, match="already enabled"):
        enable_resilient_mode(session, adapter=FakeAdapter())


def test_disable_restores_the_product_service():
    session, _ = _enable()
    disable_resilient_mode(session)
    assert not is_resilient(session)
    assert not isinstance(session._settings_service, ResilientSettingsService)
    assert "resilient" not in vars(session)
    # It can be enabled again.
    enable_resilient_mode(session, adapter=FakeAdapter())
    assert is_resilient(session)


def test_enable_requires_a_settings_service():
    session = FakeSession()
    session._settings_service = None
    with pytest.raises(ResilientError, match="no settings service"):
        enable_resilient_mode(session, adapter=FakeAdapter())


def test_user_config_is_not_modified():
    config = ResilientConfig()
    enable_resilient_mode(FakeSession(), config, adapter=FakeAdapter(), pool_size=1)
    assert config.pool.size == 1


def test_repr_reports_the_session_state():
    session, _ = _enable()
    text = repr(session.resilient)
    assert text.startswith("<ResilientSession")
    assert "enabled=True" in text
    assert "journal=" in text and "checkpoints=" in text


# -- value writes ----------------------------------------------------------------------


def test_accepted_write_is_journaled_with_its_previous_value():
    session, events = _enable()
    _set(session, "setup.intensity", 0.1)
    op = session.resilient.journal.operations[-1]
    assert (op.path, op.old_value, op.new_value) == ("setup.intensity", 0.05, 0.1)
    assert session.resilient.last_outcome.ok
    assert events == []


def test_rejected_value_raises_the_original_error_unchanged():
    # Resilient mode never changes a value to make a rejected write succeed.
    # Bounds checking is off so the server's own error is what reaches the caller.
    session, events = _enable(check_bounds=False)

    def reject(value):
        if value > 1.0:
            raise RuntimeError("Value is not in range.")

    session.settings.setup.intensity.reject = reject
    with pytest.raises(RuntimeError, match="not in range"):
        _set(session, "setup.intensity", 1.05)
    assert session.settings.setup.intensity.value == 0.05
    assert events == []
    assert len(session.resilient.journal) == 0


def test_unrepairable_error_propagates_unchanged():
    session, _ = _enable()
    error = KeyError("custom")

    def reject(value):
        raise error

    session.settings.setup.intensity.reject = reject
    with pytest.raises(KeyError) as info:
        _set(session, "setup.intensity", 0.3)
    assert info.value is error
    assert len(session.resilient.journal) == 0


def test_inactive_target_write_raises_the_original_error():
    # An inactive target raises; resilient mode does not activate a model.
    session, _ = _enable()
    session.settings.setup.plain = FakeLeaf(1.0, active=False)
    with pytest.raises(RuntimeError, match="not allowed to be set"):
        _set(session, "setup.plain", 2.0)


# -- commands, checkpoints, rollback -------------------------------------------------


def _with_iterate(session, *, fail=False):
    def iterate(iter_count=1):
        session.settings.setup.intensity.value = 0.9
        if fail:
            raise RuntimeError("Divergence detected in AMG solver")
        return iter_count

    session.settings.commands["iterate"] = iterate


def test_irreversible_command_is_checkpointed_first(tmp_path):
    session, events = _enable(tmp_path=tmp_path)
    _with_iterate(session)
    assert session._settings_service.execute_cmd("", "iterate", iter_count=3) == 3
    checkpoint = session.resilient.checkpoints[-1]
    assert checkpoint.name == "auto-iterate"
    assert [e.kind for e in events] == [EventKind.CHECKPOINT]
    op = session.resilient.journal.operations[-1]
    assert (op.command, op.args, op.checkpoint) == (
        "iterate",
        {"iter_count": 3},
        "auto-iterate",
    )


def test_failed_irreversible_command_is_rolled_back_and_raised(tmp_path):
    session, events = _enable(tmp_path=tmp_path)
    _with_iterate(session, fail=True)
    with pytest.raises(RuntimeError, match="Divergence") as info:
        session._settings_service.execute_cmd("", "iterate")
    assert session.settings.setup.intensity.value == 0.05
    assert session.resilient.last_outcome.rolled_back
    assert [e.kind for e in events] == [EventKind.CHECKPOINT, EventKind.ROLLBACK]
    if sys.version_info >= (3, 11):
        assert "restored checkpoint" in info.value.__notes__[0]


def test_auto_rollback_can_be_disabled(tmp_path):
    session, _ = _enable(tmp_path=tmp_path, auto_rollback=False)
    _with_iterate(session, fail=True)
    with pytest.raises(RuntimeError):
        session._settings_service.execute_cmd("", "iterate")
    assert session.settings.setup.intensity.value == 0.9


def test_no_automatic_checkpoint_without_a_case(tmp_path):
    session, _ = _enable(tmp_path=tmp_path)
    session.has_case = False
    _with_iterate(session)
    session._settings_service.execute_cmd("", "iterate")
    # Only the checkpoint written when resilient mode was enabled, before the
    # case was unloaded.
    assert _checkpoint_names(session) == ["enabled"]
    with pytest.raises(CheckpointError, match="nothing to checkpoint"):
        session.resilient.checkpoint("manual")


def test_failed_automatic_checkpoint_is_reported_and_the_command_runs(tmp_path):
    class _FullDisk(FakeAdapter):
        def write_checkpoint(self, session, file_path, *, include_data):
            raise OSError("No space left on device")

    session, _ = _enable(tmp_path=tmp_path, adapter=_FullDisk())
    _with_iterate(session)
    with pytest.warns(ResilientWarning, match="cannot be rolled back"):
        assert session._settings_service.execute_cmd("", "iterate", iter_count=2) == 2
    assert session.resilient.checkpoints == []


def test_clean_stop_of_a_solve_command_is_not_an_error(tmp_path):
    session, _ = _enable(tmp_path=tmp_path)

    def iterate(**kwargs):
        raise RuntimeError("()")

    session.settings.commands["iterate"] = iterate
    assert session._settings_service.execute_cmd("", "iterate") is None
    assert session.resilient.last_outcome.result == "interrupted"


def test_rollback_discards_later_checkpoints_and_journal_entries(tmp_path):
    session, _ = _enable(tmp_path=tmp_path)
    session.resilient.checkpoint("base")
    _set(session, "setup.intensity", 0.2)
    session.resilient.checkpoint("later")
    _set(session, "setup.intensity", 0.3)
    restored = session.resilient.rollback("base")
    assert restored.name == "base"
    assert session.settings.setup.intensity.value == 0.05
    assert _checkpoint_names(session) == ["enabled", "base"]
    assert len(session.resilient.journal) == 0


def test_undo_and_redo_of_value_writes():
    session, events = _enable()
    _set(session, "setup.model", "laminar")
    _set(session, "setup.model", "k-omega")
    assert session.resilient.undo().new_value == "k-omega"
    assert session.settings.setup.model.value == "laminar"
    session.resilient.undo()
    assert session.settings.setup.model.value == "k-epsilon"
    session.resilient.redo()
    assert session.settings.setup.model.value == "laminar"
    assert [e.kind for e in events] == [EventKind.UNDO, EventKind.UNDO, EventKind.REDO]


def test_structural_changes_are_journaled():
    session, _ = _enable()
    session._settings_service.create("setup", "new_zone")
    op = session.resilient.journal.operations[-1]
    assert (op.method, op.path, op.args) == ("create", "setup", ("new_zone",))


# -- standby pools --------------------------------------------------------------------


def _session_with_iterate(**kwargs):
    session = FakeSession()
    _with_iterate(session)
    return session


def _pool_session(tmp_path, *, size=2, **config):
    adapter = FakeAdapter(factory=_session_with_iterate)
    session, events = _enable(
        session=_session_with_iterate(),
        tmp_path=tmp_path,
        adapter=adapter,
        pool=PoolConfig(size=size),
        **config,
    )
    return session, events, adapter


def _wait_for(condition, timeout=5.0):
    deadline = time.monotonic() + timeout
    while not condition():
        assert time.monotonic() < deadline, "timed out"
        time.sleep(0.01)


# -- keeping standbys up to date --------------------------------------------------


def test_changes_that_succeed_are_applied_to_every_standby(tmp_path):
    session, _, adapter = _pool_session(tmp_path, size=3)
    standbys = session.resilient.pool.standbys
    _set(session, "setup.intensity", 0.4)
    _set(session, "setup.model", "laminar")
    # iterate is not repeated on standbys: it is covered by the solve tests below.
    session._settings_service.create("setup", "new_zone")
    assert session.resilient.wait_for_standbys(timeout=5)
    assert len(standbys) == 2
    for standby in standbys:
        assert standby.settings.setup.model.value == "laminar"
        assert hasattr(standby.settings.setup, "new_zone")


def test_a_solve_is_not_repeated_on_standbys_until_the_next_checkpoint(tmp_path):
    session, _, adapter = _pool_session(tmp_path)
    standby = adapter.launched[0]
    _set(session, "setup.intensity", 0.4)
    # iterate sets the intensity to 0.9 on the session that runs it.
    session._settings_service.execute_cmd("", "iterate", iter_count=2)
    assert not session.resilient.wait_for_standbys(timeout=5)
    assert standby.settings.setup.intensity.value == 0.4
    assert "iterate" not in [call[2] for call in service_of(standby).calls]
    session.resilient.checkpoint("after solve")
    assert session.resilient.wait_for_standbys(timeout=5)
    assert standby.settings.setup.intensity.value == 0.9


def test_failover_after_a_solve_needs_a_checkpoint_after_it(tmp_path):
    session, _, _ = _pool_session(tmp_path)
    session._settings_service.execute_cmd("", "iterate", iter_count=2)
    session.crash()
    with pytest.raises(FailoverError, match="checkpoint"):
        session._settings_service.get_var("setup.intensity")


def test_failover_after_a_solve_and_a_checkpoint_succeeds(tmp_path):
    session, _, adapter = _pool_session(tmp_path)
    session._settings_service.execute_cmd("", "iterate", iter_count=2)
    session.resilient.checkpoint("after solve")
    session.crash()
    with pytest.warns(ResilientFailoverWarning):
        assert session._settings_service.get_var("setup.intensity") == 0.9
    assert session.resilient.active_session is adapter.launched[0]


# -- periodic checkpoints (mode 5: checkpoint plus the journal since it) --------------


def test_no_periodic_checkpoints_by_default(tmp_path):
    session, _ = _enable(tmp_path=tmp_path)
    for value in (0.1, 0.2, 0.3, 0.4, 0.5):
        _set(session, "setup.intensity", value)
    assert _checkpoint_names(session) == ["enabled"]


def test_checkpoint_every_ops_counts_the_journal_since_the_newest_checkpoint(
    tmp_path,
):
    session, events = _enable(tmp_path=tmp_path, checkpoint_every_ops=3)
    # Enabling wrote the "enabled" checkpoint at journal seq 0, so the first
    # periodic checkpoint is due after three operations.
    _set(session, "setup.intensity", 0.1)
    _set(session, "setup.intensity", 0.2)
    assert len(session.resilient.checkpoints) == 1
    _set(session, "setup.intensity", 0.3)
    assert len(session.resilient.checkpoints) == 2
    # The checkpoint covers every operation recorded so far, so the next one is
    # due only after three more.
    assert session.resilient.checkpoints[-1].journal_seq == 3
    _set(session, "setup.intensity", 0.4)
    _set(session, "setup.intensity", 0.5)
    assert len(session.resilient.checkpoints) == 2
    _set(session, "setup.intensity", 0.6)
    assert len(session.resilient.checkpoints) == 3
    assert session.resilient.checkpoints[-1].name.startswith("periodic-")
    assert [e.kind for e in events] == [EventKind.CHECKPOINT] * 2


def test_checkpoint_every_seconds_is_measured_from_the_last_checkpoint(tmp_path):
    session, _ = _enable(tmp_path=tmp_path, checkpoint_every_seconds=0.2)
    # The checkpoint written when resilient mode was enabled starts the timer.
    _set(session, "setup.intensity", 0.1)
    assert len(session.resilient.checkpoints) == 1
    time.sleep(0.25)
    _set(session, "setup.intensity", 0.2)
    assert len(session.resilient.checkpoints) == 2
    # The timer restarts with the new checkpoint, so the next write is not due.
    _set(session, "setup.intensity", 0.3)
    assert len(session.resilient.checkpoints) == 2


def test_periodic_checkpoint_is_skipped_without_a_case(tmp_path):
    session, _ = _enable(tmp_path=tmp_path, checkpoint_every_ops=1)
    session.has_case = False
    _set(session, "setup.intensity", 0.1)
    assert _checkpoint_names(session) == ["enabled"]
    assert session.resilient.last_outcome.ok


def test_failed_periodic_checkpoint_is_reported_and_the_change_is_kept(tmp_path):
    class _FullDisk(FakeAdapter):
        def write_checkpoint(self, session, file_path, *, include_data):
            raise OSError("No space left on device")

    session, _ = _enable(tmp_path=tmp_path, adapter=_FullDisk(), checkpoint_every_ops=1)
    with pytest.warns(ResilientWarning, match="periodic checkpoint"):
        _set(session, "setup.intensity", 0.7)
    assert session.settings.setup.intensity.value == 0.7
    assert session.resilient.checkpoints == []


def test_checkpoint_after_a_solve_lets_standbys_and_failover_pass_the_solve(tmp_path):
    session, _, adapter = _pool_session(tmp_path, checkpoint_after_solve=True)
    standby = adapter.launched[0]
    _set(session, "setup.intensity", 0.4)
    session._settings_service.execute_cmd("", "iterate", iter_count=2)
    # The checkpoint after the solve brings the standby up to the solved state.
    assert session.resilient.wait_for_standbys(timeout=5)
    assert standby.settings.setup.intensity.value == 0.9
    session.crash()
    with pytest.warns(ResilientFailoverWarning):
        assert session._settings_service.get_var("setup.intensity") == 0.9


def test_checkpoint_after_solve_is_off_for_other_commands(tmp_path):
    session, _ = _enable(tmp_path=tmp_path, checkpoint_after_solve=True)
    session.settings.commands["noop"] = lambda **kwargs: None
    session._settings_service.execute_cmd("", "noop")
    assert _checkpoint_names(session) == ["enabled"]


@pytest.mark.parametrize(
    "option, value",
    [
        ("checkpoint_every_ops", 0),
        ("checkpoint_every_seconds", 0),
    ],
)
def test_periodic_checkpoint_limits_must_be_positive(option, value):
    with pytest.raises(ValueError, match=option):
        ResilientConfig(**{option: value})


def test_a_hung_command_on_a_dead_server_fails_over(tmp_path):
    session, _, adapter = _pool_session(tmp_path, command_heartbeat=0.05)
    standby = adapter.launched[0]

    def hang_then_die(**kwargs):
        session.crash()
        time.sleep(0.3)

    session.settings.commands["iterate"] = hang_then_die
    with (
        pytest.warns(ResilientFailoverWarning),
        pytest.raises(TimeoutError, match="stopped responding"),
    ):
        session._settings_service.execute_cmd("", "iterate", iter_count=3)
    assert session.resilient.active_session is standby
    assert "iterate" not in [call[2] for call in service_of(standby).calls]


def test_a_slow_command_on_a_live_server_is_waited_for(tmp_path):
    session, _ = _enable(tmp_path=tmp_path, command_heartbeat=0.02)

    def slow(**kwargs):
        time.sleep(0.1)
        return 5

    session.settings.commands["iterate"] = slow
    assert session._settings_service.execute_cmd("", "iterate", iter_count=1) == 5
    assert session.resilient.last_outcome.ok


def test_without_a_single_client_a_standby_is_not_rebuilt_from_the_journal(tmp_path):
    # No case is loaded at enable time, so there is no initial checkpoint. The
    # standby can then be rebuilt only from the journal, which is not allowed
    # without a single client.
    session = _session_with_iterate()
    session.has_case = False
    _enable(
        session=session,
        tmp_path=tmp_path,
        adapter=FakeAdapter(factory=_session_with_iterate),
        pool=PoolConfig(size=2),
        single_client=False,
    )
    _set(session, "setup.intensity", 0.4)
    session.crash()
    with pytest.raises(FailoverError, match="checkpoint"):
        session._settings_service.get_var("setup.intensity")


def test_a_pool_of_several_sessions_warns_about_licenses():
    with pytest.warns(ResilientWarning, match="license"):
        PoolConfig(size=2)


def test_failed_calls_and_output_commands_are_not_applied_to_standbys(tmp_path):
    session, _, adapter = _pool_session(tmp_path, check_bounds=False)
    standby = adapter.launched[0]
    written = []
    session.settings.commands["write_case"] = lambda **kwargs: written.append(kwargs)

    def reject(value):
        raise RuntimeError("Value is not in range.")

    session.settings.setup.intensity.reject = reject
    with pytest.raises(RuntimeError, match="not in range"):
        _set(session, "setup.intensity", 2.0)
    session._settings_service.execute_cmd("", "write_case", file_name="a.cas.h5")
    assert session.resilient.wait_for_standbys(timeout=5)
    assert written == [{"file_name": "a.cas.h5"}]
    assert service_of(standby).calls == []


def test_undo_redo_and_rollback_are_applied_to_standbys(tmp_path):
    session, _, adapter = _pool_session(tmp_path)
    standby = adapter.launched[0]
    _set(session, "setup.intensity", 0.4)
    session.resilient.checkpoint("base")
    _set(session, "setup.intensity", 0.7)
    session.resilient.undo()
    assert session.resilient.wait_for_standbys(timeout=5)
    assert standby.settings.setup.intensity.value == 0.4
    session.resilient.redo()
    assert session.resilient.wait_for_standbys(timeout=5)
    assert standby.settings.setup.intensity.value == 0.7
    session.resilient.rollback("base")
    assert session.resilient.wait_for_standbys(timeout=5)
    assert standby.settings.setup.intensity.value == 0.4
    assert standby.settings.file.reads


def test_an_out_of_sync_standby_is_back_in_sync_at_the_next_checkpoint(tmp_path):
    session, _, adapter = _pool_session(tmp_path)
    standby = adapter.launched[0]
    _make_out_of_sync(session, standby)
    _set(session, "setup.intensity", 0.3)
    session.resilient.checkpoint("later")
    assert session.resilient.wait_for_standbys(timeout=5)
    assert standby.settings.setup.model.value == "laminar"
    assert standby.settings.setup.intensity.value == 0.3
    # Later changes are applied again.
    _set(session, "setup.intensity", 0.6)
    assert session.resilient.wait_for_standbys(timeout=5)
    assert standby.settings.setup.intensity.value == 0.6


def test_an_interrupted_solve_puts_standbys_out_of_sync_until_a_checkpoint(tmp_path):
    session, _, adapter = _pool_session(tmp_path)
    standby = adapter.launched[0]

    def interrupted(**kwargs):
        raise RuntimeError("()")

    session.settings.commands["iterate"] = interrupted
    session._settings_service.execute_cmd("", "iterate", iter_count=100)
    # It stopped part way, so it is not repeated on the standby.
    assert not session.resilient.wait_for_standbys(timeout=5)
    assert "iterate" not in [call[2] for call in service_of(standby).calls]
    session.resilient.checkpoint("after")
    assert session.resilient.wait_for_standbys(timeout=5)


def test_a_replacement_standby_catches_up(tmp_path):
    session, _, adapter = _pool_session(tmp_path)
    _set(session, "setup.model", "laminar")
    session.crash()
    with pytest.warns(ResilientFailoverWarning):
        session._settings_service.get_var("setup.model")
    # A replacement standby is launched in the background, then caught up.
    _wait_for(lambda: len(session.resilient.pool.standbys) == 1)
    assert session.resilient.wait_for_standbys(timeout=5)
    replacement = adapter.launched[1]
    assert replacement.settings.setup.model.value == "laminar"
    # It is kept up to date from then on.
    _set(session, "setup.intensity", 0.2)
    assert session.resilient.wait_for_standbys(timeout=5)
    assert replacement.settings.setup.intensity.value == 0.2


# -- failover ---------------------------------------------------------------------


def test_crash_without_standbys_raises_the_original_error():
    session, _ = _enable()
    session.crash()
    with pytest.raises(ConnectionError, match="Socket closed"):
        _set(session, "setup.intensity", 0.5)


def test_crash_fails_over_to_an_up_to_date_standby(tmp_path):
    session, events, adapter = _pool_session(tmp_path)
    _set(session, "setup.intensity", 0.4)
    _set(session, "setup.model", "laminar")
    session.crash()
    with pytest.warns(ResilientFailoverWarning), pytest.raises(ConnectionError):
        _set(session, "setup.intensity", 0.6)
    standby = session.resilient.active_session
    assert standby is adapter.launched[0]
    # The standby has the state from before the failed write. It was kept up to
    # date, so it was not rebuilt from a checkpoint.
    assert standby.settings.setup.model.value == "laminar"
    assert standby.settings.setup.intensity.value == 0.4
    assert standby.settings.file.reads == []
    assert session.resilient.last_outcome.failed_over
    assert not session.resilient.last_outcome.ok
    assert events[-1].kind is EventKind.FAILOVER
    # Both the original and the new session route through the same proxy.
    assert session._settings_service is standby._settings_service
    assert standby.resilient is session.resilient
    # Running the write again applies it on the standby.
    _set(session, "setup.intensity", 0.6)
    assert standby.settings.setup.intensity.value == 0.6


def _make_out_of_sync(session, standby):
    """Make ``standby`` miss a write that succeeds on ``session``."""

    def reject(value):
        raise RuntimeError("rejected on the standby")

    standby.settings.setup.model.reject = reject
    with pytest.warns(ResilientWarning, match="out of sync"):
        _set(session, "setup.model", "laminar")
        assert not session.resilient.wait_for_standbys(timeout=5)
    standby.settings.setup.model.reject = None


def test_an_out_of_sync_standby_is_rebuilt_from_the_newest_checkpoint(tmp_path):
    session, _, adapter = _pool_session(tmp_path)
    standby = adapter.launched[0]
    session.resilient.checkpoint("base")
    _make_out_of_sync(session, standby)
    session.crash()
    with pytest.warns(ResilientFailoverWarning):
        session._settings_service.get_var("setup.model")
    assert session.resilient.active_session is standby
    # Restored from the checkpoint, then the later write was replayed.
    assert standby.settings.file.reads
    assert standby.settings.setup.model.value == "laminar"


def test_a_command_that_hit_a_dead_server_is_not_repeated(tmp_path):
    session, _, adapter = _pool_session(tmp_path)
    session.crash()
    with pytest.warns(ResilientFailoverWarning), pytest.raises(ConnectionError) as info:
        session._settings_service.execute_cmd("", "iterate", iter_count=7)
    standby = session.resilient.active_session
    assert standby is adapter.launched[0]
    assert "iterate" not in [call[2] for call in service_of(standby).calls]
    outcome = session.resilient.last_outcome
    assert outcome.failed_over and not outcome.ok
    if sys.version_info >= (3, 11):
        assert "not repeated" in info.value.__notes__[-1]
    # Running the command again runs it on the standby.
    assert session._settings_service.execute_cmd("", "iterate", iter_count=7) == 7


def _crash_on(target, crashed):
    """Mimic a call that makes the server of ``target`` fail."""
    crashed.append(target)
    target.crash()
    raise ConnectionError("failed to connect to all addresses; Socket closed")


def test_a_command_that_crashes_the_server_does_not_crash_the_standby(tmp_path):
    session, events, adapter = _pool_session(tmp_path)
    standby = adapter.launched[0]
    crashed = []
    # The command crashes whichever server runs it.
    for target in (session, standby):
        target.settings.commands["poison"] = lambda target=target: _crash_on(
            target, crashed
        )
    with pytest.warns(ResilientFailoverWarning), pytest.raises(ConnectionError) as info:
        session._settings_service.execute_cmd("", "poison")
    assert crashed == [session]
    assert session.resilient.active_session is standby
    assert standby.serving
    assert [e.kind for e in events].count(EventKind.FAILOVER) == 1
    if sys.version_info >= (3, 11):
        assert "not repeated" in info.value.__notes__[-1]
    # The standby keeps serving.
    _set(session, "setup.intensity", 0.3)
    assert standby.settings.setup.intensity.value == 0.3


def test_a_write_that_crashes_the_server_does_not_crash_the_standby(tmp_path):
    session, _, adapter = _pool_session(tmp_path)
    standby = adapter.launched[0]
    crashed = []
    for target in (session, standby):
        target.settings.setup.intensity.reject = lambda value, target=target: _crash_on(
            target, crashed
        )
    with pytest.warns(ResilientFailoverWarning), pytest.raises(ConnectionError):
        _set(session, "setup.intensity", 0.7)
    assert crashed == [session]
    assert session.resilient.active_session is standby
    assert standby.serving
    assert standby.settings.setup.intensity.value == 0.05


def test_read_on_a_dead_server_fails_over_and_is_repeated(tmp_path):
    session, _, adapter = _pool_session(tmp_path)
    _set(session, "setup.intensity", 0.3)
    session.crash()
    # Navigating the settings tree usually reads attributes before writing.
    with pytest.warns(ResilientFailoverWarning):
        value = session._settings_service.get_var("setup.intensity")
    assert value == 0.3
    assert session.resilient.active_session is adapter.launched[0]


def test_read_errors_of_a_live_server_do_not_fail_over(tmp_path):
    session, _, _ = _pool_session(tmp_path)
    with pytest.raises(LookupError):
        session._settings_service.get_var("setup.missing")
    assert session.resilient.active_session is session


def test_calls_that_saw_the_same_crash_fail_over_once(tmp_path):
    session, events, _ = _pool_session(tmp_path, size=3)
    session.crash()
    with pytest.warns(ResilientFailoverWarning):
        session._settings_service.get_attrs("setup", ["active?"])
    standby = session.resilient.active_session
    # A call that started on the dead session before the failover finished.
    controller = session.resilient._controller
    controller._failover(controller._classifier.classify(ConnectionError()), session)
    assert session.resilient.active_session is standby
    assert [e.kind for e in events].count(EventKind.FAILOVER) == 1


def test_failover_needs_a_checkpoint_when_the_history_is_unknown(tmp_path):
    adapter = FakeAdapter(factory=FakeSession)
    session = FakeSession()
    # No case is loaded, so enabling writes no initial checkpoint.
    session.has_case = False
    enable_resilient_mode(
        session,
        ResilientConfig(
            pool=PoolConfig(size=2), checkpoint=CheckpointConfig(directory=tmp_path)
        ),
        adapter=adapter,
    )
    assert session.resilient.checkpoints == []
    session.crash()
    with pytest.raises(FailoverError, match="checkpoint"):
        _set(session, "setup.intensity", 0.5)


def test_an_unlaunched_session_is_checkpointed_on_enable_so_a_standby_takes_over(
    tmp_path,
):
    # Enabling on a session that PyFluent did not launch leaves no journal history.
    # The case loaded at enable time is checkpointed, so a standby can be rebuilt
    # from that checkpoint and the journal since it.
    adapter = FakeAdapter(factory=FakeSession)
    session = FakeSession()
    enable_resilient_mode(
        session,
        ResilientConfig(
            pool=PoolConfig(size=2), checkpoint=CheckpointConfig(directory=tmp_path)
        ),
        adapter=adapter,
    )
    assert _checkpoint_names(session) == ["enabled"]
    _set(session, "setup.intensity", 0.5)
    session.crash()
    with pytest.warns(ResilientFailoverWarning):
        assert session._settings_service.get_var("setup.intensity") == 0.5
    assert session.resilient.active_session is adapter.launched[0]


def test_a_failed_initial_checkpoint_warns_and_enabling_continues(tmp_path):
    class _FullDisk(FakeAdapter):
        def write_checkpoint(self, session, file_path, *, include_data):
            raise OSError("No space left on device")

    with pytest.warns(ResilientWarning, match="initial checkpoint failed"):
        session, _ = _enable(tmp_path=tmp_path, adapter=_FullDisk())
    assert is_resilient(session)
    assert session.resilient.checkpoints == []


def _restartable(tmp_path, *, factory=None, **config):
    """A single session that is replaced by a new one when it fails."""
    adapter = FakeAdapter(factory=factory or _session_with_iterate)
    session, events = _enable(
        session=_session_with_iterate(),
        tmp_path=tmp_path,
        adapter=adapter,
        cold_restart=True,
        **config,
    )
    return session, events, adapter


# -- cold restart (single session, no pool) ------------------------------------------


def test_without_cold_restart_a_failed_single_session_is_not_replaced(tmp_path):
    adapter = FakeAdapter(factory=_session_with_iterate)
    session, _ = _enable(
        session=_session_with_iterate(),
        tmp_path=tmp_path,
        adapter=adapter,
    )
    _set(session, "setup.intensity", 0.4)
    session.crash()
    with pytest.raises(ConnectionError) as info:
        _set(session, "setup.intensity", 0.6)
    assert adapter.launched == []
    assert session.resilient.active_session is session
    assert any("cold restart" in note for note in info.value.__notes__)


def test_cold_restart_replaces_a_failed_session_and_rebuilds_it(tmp_path):
    session, events, adapter = _restartable(tmp_path)
    _set(session, "setup.intensity", 0.4)
    _set(session, "setup.model", "laminar")
    session.crash()
    with pytest.warns(ResilientFailoverWarning), pytest.raises(ConnectionError):
        _set(session, "setup.intensity", 0.6)
    new = session.resilient.active_session
    assert new is adapter.launched[0]
    # Rebuilt from the journal, since no checkpoint was written.
    assert new.settings.setup.intensity.value == 0.4
    assert new.settings.setup.model.value == "laminar"
    assert session.resilient.last_outcome.failed_over
    assert events[-1].kind is EventKind.FAILOVER
    assert "rebuilt from the newest checkpoint" in events[-1].message
    # The failed call was not repeated; running it again applies it.
    _set(session, "setup.intensity", 0.6)
    assert new.settings.setup.intensity.value == 0.6


def test_cold_restart_rebuilds_from_the_newest_checkpoint_and_journal(tmp_path):
    session, _, adapter = _restartable(tmp_path)
    _set(session, "setup.intensity", 0.4)
    session.resilient.checkpoint("base")
    _set(session, "setup.model", "laminar")
    session.crash()
    with pytest.warns(ResilientFailoverWarning), pytest.raises(ConnectionError):
        _set(session, "setup.intensity", 0.6)
    new = adapter.launched[0]
    assert new.settings.setup.intensity.value == 0.4
    assert new.settings.setup.model.value == "laminar"


def test_cold_restart_that_cannot_launch_raises_a_failover_error(tmp_path):
    def no_license():
        raise RuntimeError("no license")

    session, _, adapter = _restartable(tmp_path, factory=no_license)
    session.crash()
    with pytest.raises(FailoverError, match="could not be launched: no license"):
        _set(session, "setup.intensity", 0.5)
    assert adapter.launched == []
    assert session.resilient.active_session is session


def test_cold_restart_whose_replay_fails_exits_the_new_session(tmp_path):
    def reject(value):
        raise RuntimeError("rejected on the new session")

    def rejecting_session():
        new = _session_with_iterate()
        new.settings.setup.model.reject = reject
        return new

    session, _, adapter = _restartable(tmp_path, factory=rejecting_session)
    _set(session, "setup.model", "laminar")
    session.crash()
    with pytest.raises(FailoverError, match="could not be brought to the state"):
        _set(session, "setup.intensity", 0.5)
    assert adapter.launched[0].exited
    assert session.resilient.active_session is session


def test_cold_restart_after_an_unchecked_solve_needs_a_checkpoint(tmp_path):
    session, _, adapter = _restartable(tmp_path)
    session._settings_service.execute_cmd("", "iterate", iter_count=2)
    session.crash()
    with pytest.raises(FailoverError, match="checkpoint"):
        _set(session, "setup.intensity", 0.5)
    assert adapter.launched[0].exited


def test_a_restarted_session_that_fails_again_is_restarted_again(tmp_path):
    session, _, adapter = _restartable(tmp_path)
    _set(session, "setup.intensity", 0.4)
    session.crash()
    with pytest.warns(ResilientFailoverWarning), pytest.raises(ConnectionError):
        _set(session, "setup.intensity", 0.5)
    first = session.resilient.active_session
    first.crash()
    with pytest.warns(ResilientFailoverWarning), pytest.raises(ConnectionError):
        _set(session, "setup.intensity", 0.6)
    second = session.resilient.active_session
    assert second is adapter.launched[1]
    assert second.settings.setup.intensity.value == 0.4
    # The restarted session that failed is exited; the original is left to the user.
    assert first.exited
    assert not session.exited


# -- opt-in checks: bounds, write verification and process watch ---------------


class _RoundingLeaf(FakeLeaf):
    """A setting that stores numbers rounded to one decimal place."""

    def set_state(self, value):
        super().set_state(round(value, 1))


def test_number_outside_the_bounds_is_rejected_before_it_is_sent_or_journaled():
    session, events = _enable(check_bounds=True)
    with pytest.raises(ValueError, match=r"setup\.intensity must be between 0\.0"):
        _set(session, "setup.intensity", 2.0)
    assert session.settings.setup.intensity.value == 0.05
    assert len(session.resilient.journal) == 0
    assert events == []


@pytest.mark.parametrize(
    ("minimum", "maximum", "value", "message"),
    [
        (0.0, None, -1.0, "at least 0.0"),
        (None, 1.0, 2.0, "at most 1.0"),
    ],
)
def test_bounds_with_only_one_end_are_checked_on_that_end(
    minimum, maximum, value, message
):
    session, _ = _enable(check_bounds=True)
    session.settings.setup.intensity.minimum = minimum
    session.settings.setup.intensity.maximum = maximum
    with pytest.raises(ValueError, match=message):
        _set(session, "setup.intensity", value)


def test_numbers_on_the_bounds_are_accepted_and_journaled():
    session, _ = _enable(check_bounds=True)
    _set(session, "setup.intensity", 0.0)
    _set(session, "setup.intensity", 1.0)
    assert session.settings.setup.intensity.value == 1.0
    assert len(session.resilient.journal) == 2


def test_bounds_are_not_checked_for_non_numbers_or_settings_without_bounds():
    session, _ = _enable(check_bounds=True)
    _set(session, "setup.intensity", "0.5")
    _set(session, "setup.model", "laminar")
    assert session.settings.setup.intensity.value == "0.5"


def test_bounds_check_can_be_turned_off():
    # With the check off, an out-of-range value is sent to the server as-is.
    session, _ = _enable(check_bounds=False)
    _set(session, "setup.intensity", 2.0)
    assert session.settings.setup.intensity.value == 2.0


def test_bounds_lookup_on_a_dead_server_fails_over_instead_of_rejecting_the_value(
    tmp_path,
):
    session, _, adapter = _pool_session(tmp_path, check_bounds=True)
    session.crash()
    with pytest.warns(ResilientFailoverWarning), pytest.raises(ConnectionError):
        _set(session, "setup.intensity", 2.0)
    standby = session.resilient.active_session
    assert standby is adapter.launched[0]
    assert standby.settings.setup.intensity.value == 0.05


def test_stored_value_that_differs_from_the_sent_one_is_reported_not_raised():
    session, events = _enable(verify_writes=True)
    session.settings.setup.intensity = _RoundingLeaf(0.05, minimum=0.0, maximum=1.0)
    with pytest.warns(ResilientWarning, match="server stored 0.1"):
        _set(session, "setup.intensity", 0.123)
    assert session.settings.setup.intensity.value == 0.1
    mismatches = [e for e in events if e.kind is EventKind.WRITE_MISMATCH]
    assert len(mismatches) == 1
    assert mismatches[0].path == "setup.intensity"


def test_writes_the_server_stores_as_sent_are_not_reported():
    session, events = _enable(verify_writes=True)
    _set(session, "setup.intensity", 0.5)
    _set(session, "setup.model", "laminar")
    assert not [e for e in events if e.kind is EventKind.WRITE_MISMATCH]


def test_write_verification_can_be_turned_off():
    # With verification off, a value the server rounds is not reported.
    session, events = _enable(verify_writes=False)
    session.settings.setup.intensity = _RoundingLeaf(0.05)
    _set(session, "setup.intensity", 0.123)
    assert session.settings.setup.intensity.value == 0.1
    assert not [e for e in events if e.kind is EventKind.WRITE_MISMATCH]


def test_write_after_the_local_process_exits_fails_over_before_the_write(tmp_path):
    session, events, adapter = _pool_session(tmp_path, watch_process=True)
    session.process_alive = False
    with (
        pytest.warns(ResilientFailoverWarning),
        pytest.raises(ConnectionError, match="exited before setup.intensity"),
    ):
        _set(session, "setup.intensity", 0.5)
    standby = session.resilient.active_session
    assert standby is adapter.launched[0]
    # The write was not sent to the dead process, nor to the standby.
    assert session.settings.setup.intensity.value == 0.05
    assert standby.settings.setup.intensity.value == 0.05
    assert EventKind.PROCESS_EXITED in [e.kind for e in events]


def test_command_after_the_local_process_exits_fails_over_before_it_runs(tmp_path):
    session, _, adapter = _pool_session(tmp_path, watch_process=True)
    session.process_alive = False
    with pytest.warns(ResilientFailoverWarning), pytest.raises(ConnectionError):
        session._settings_service.execute_cmd("", "iterate", iter_count=2)
    standby = session.resilient.active_session
    assert standby is adapter.launched[0]
    assert standby.settings.setup.intensity.value == 0.05


def test_process_exit_check_can_be_turned_off():
    session, events = _enable(watch_process=False)
    session.process_alive = False
    _set(session, "setup.intensity", 0.5)
    assert session.settings.setup.intensity.value == 0.5
    assert not [e for e in events if e.kind is EventKind.PROCESS_EXITED]


class _UnreadableLeaf(FakeLeaf):
    """A setting the server accepts but cannot report back."""

    def get_state(self):
        raise RuntimeError("cannot read back")


def test_a_write_that_cannot_be_read_back_is_neither_raised_nor_reported():
    session, events = _enable(verify_writes=True)
    session.settings.setup.intensity = _UnreadableLeaf(0.05)
    _set(session, "setup.intensity", 0.5)
    assert session.settings.setup.intensity.value == 0.5
    assert not [e for e in events if e.kind is EventKind.WRITE_MISMATCH]


def test_numeric_setting_without_bounds_accepts_any_number():
    # Unknown bounds never block a write, so only settings with bounds are checked.
    session, _ = _enable(check_bounds=True)
    session.settings.setup.intensity = FakeLeaf(0.05)
    _set(session, "setup.intensity", 250.0)
    assert session.settings.setup.intensity.value == 250.0


@pytest.mark.parametrize(
    ("sent", "stored", "same"),
    [
        (0.1 + 0.2, 0.3, True),  # float rounding noise is not a mismatch
        (float("nan"), float("nan"), True),
        (0.1, 0.2, False),
        (0.5, "0.5", False),  # a string is not stored as the number that was sent
    ],
)
def test_stored_value_is_compared_with_a_small_tolerance(sent, stored, same):
    assert _same_value(sent, stored) is same


class _Incomparable:
    def __eq__(self, other):
        raise TypeError("cannot compare")


def test_a_value_that_cannot_be_compared_is_not_reported_as_a_mismatch():
    assert _same_value(_Incomparable(), 1) is True


def test_transcript_follows_the_session_after_failover(tmp_path):
    streams, stopped = [], []

    def stream(session, sink):
        streams.append(session)
        return lambda: stopped.append(session)

    adapter = FakeAdapter(factory=_session_with_iterate)
    adapter.stream_transcript = stream
    session, _ = _enable(
        session=_session_with_iterate(),
        tmp_path=tmp_path,
        adapter=adapter,
        pool=PoolConfig(size=2),
        transcript=True,
    )
    original = streams[0]
    session.crash()
    with pytest.warns(ResilientFailoverWarning), pytest.raises(ConnectionError):
        _set(session, "setup.intensity", 0.6)
    # The old stream is stopped and the standby is streamed instead.
    standby = session.resilient.active_session
    assert stopped == [original]
    assert streams[-1] is standby


def test_exiting_the_original_session_exits_the_restarted_one(tmp_path):
    session, _, adapter = _restartable(tmp_path)
    session.crash()
    with pytest.warns(ResilientFailoverWarning), pytest.raises(ConnectionError):
        _set(session, "setup.intensity", 0.5)
    session.exit()
    assert adapter.launched[0].exited


def test_a_read_on_a_dead_session_is_repeated_on_the_restarted_one(tmp_path):
    session, _, adapter = _restartable(tmp_path)
    _set(session, "setup.intensity", 0.3)
    session.crash()
    with pytest.warns(ResilientFailoverWarning):
        value = session._settings_service.get_var("setup.intensity")
    assert value == 0.3
    assert session.resilient.active_session is adapter.launched[0]


def test_cold_restart_needs_a_way_to_launch_sessions():
    with pytest.raises(ResilientError, match="launch standby"):
        enable_resilient_mode(
            FakeSession(),
            ResilientConfig(cold_restart=True),
            adapter=FakeAdapter(),
        )

    with pytest.raises(ResilientError, match="launch standby"):
        enable_resilient_mode(FakeSession(), adapter=FakeAdapter(), pool_size=2)


def test_pool_launcher_from_config_takes_precedence():
    launched = []

    def launcher():
        launched.append(FakeSession())
        return launched[-1]

    session = FakeSession()
    enable_resilient_mode(
        session,
        ResilientConfig(pool=PoolConfig(size=2, launcher=launcher)),
        adapter=FakeAdapter(),
    )
    assert session.resilient.pool.standbys == launched


def test_exiting_the_session_exits_the_standbys(tmp_path):
    session, _, adapter = _pool_session(tmp_path, size=3)
    session.exit()
    assert all(standby.exited for standby in adapter.launched)


def test_after_failover_exiting_the_original_session_exits_the_pool(tmp_path):
    session, _, adapter = _pool_session(tmp_path)
    session.crash()
    with pytest.warns(ResilientFailoverWarning), pytest.raises(ConnectionError):
        _set(session, "setup.intensity", 0.6)
    promoted = session.resilient.active_session
    # The dead original session is left for the user to exit.
    assert not session.exited
    session.exit()
    assert promoted.exited


def test_disable_exits_the_standbys(tmp_path):
    session, _, adapter = _pool_session(tmp_path)
    session.resilient.disable()
    assert adapter.launched[0].exited
    assert not session.exited


def test_listener_errors_do_not_break_the_session():
    session, _ = _enable()

    def broken(event):
        raise ValueError("listener bug")

    session.resilient.on_event(broken)
    session.resilient.checkpoint("manual")
    assert session.resilient.checkpoints[-1].name == "manual"


def test_a_call_that_failed_over_is_flagged_on_its_record(tmp_path):
    session, _, _ = _pool_session(tmp_path)
    records = []
    session.resilient.on_call(records.append)
    _set(session, "setup.intensity", 0.4)
    session.crash()
    with pytest.warns(ResilientFailoverWarning), pytest.raises(ConnectionError):
        _set(session, "setup.intensity", 0.6)
    assert [r.failed_over for r in records] == [False, True]
    assert not records[-1].ok


def test_internal_leaf_without_activity_info():
    session, _ = _enable()
    session.settings.setup.plain = FakeLeaf(1)
    _set(session, "setup.plain", 2)
    assert session.settings.setup.plain.value == 2
