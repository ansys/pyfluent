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

"""Standby mirror sync state, independent of the Fluent session.

A solve makes a standby out of sync. The worker reaches that invalidation only
after the jobs queued before it, so the mirror must report out of sync at once.
Otherwise a checkpoint written in between would see a synced standby, skip the
resync, and leave the standby behind for good.
"""

import threading

import pytest

from ansys.fluent.core.resilient.engine.mirror import StandbyMirror

pytestmark = pytest.mark.resilient


def _mirror(synced=True):
    return StandbyMirror(object(), synced=synced, on_error=lambda *args: None)


def test_invalidation_is_visible_before_the_worker_reaches_it():
    mirror = _mirror()
    gate = threading.Event()
    try:
        # Keep the worker busy with an earlier change, so the invalidation waits
        # behind it in the queue.
        mirror.submit("earlier change", lambda: gate.wait(5))
        mirror.invalidate("a solve")
        assert not mirror.synced
        gate.set()
        assert mirror.wait(5)
        assert not mirror.synced
    finally:
        gate.set()
        mirror.close()


def test_resync_queued_after_an_invalidation_restores_sync_and_runs_after_it():
    mirror = _mirror()
    gate = threading.Event()
    ran = []
    try:
        mirror.submit("earlier change", lambda: gate.wait(5))
        mirror.invalidate("a solve")
        # What a checkpoint written in between does: queue the resync because the
        # mirror is not synced.
        assert not mirror.synced
        mirror.submit("restore", lambda: ran.append("restore"), resync=True)
        gate.set()
        assert mirror.wait(5)
        assert mirror.synced
        assert ran == ["restore"]
    finally:
        gate.set()
        mirror.close()


def test_changes_queued_after_an_invalidation_are_skipped_until_a_resync():
    mirror = _mirror()
    gate = threading.Event()
    ran = []
    try:
        mirror.submit("earlier change", lambda: gate.wait(5))
        mirror.invalidate("a solve")
        # This change would apply to the wrong state, so it must not run.
        mirror.submit("later change", lambda: ran.append("later"))
        mirror.submit("restore", lambda: ran.append("restore"), resync=True)
        gate.set()
        assert mirror.wait(5)
        assert ran == ["restore"]
        assert mirror.synced
    finally:
        gate.set()
        mirror.close()


def test_invalidating_a_closed_mirror_is_a_no_op():
    mirror = _mirror()
    mirror.close()
    mirror.invalidate("a solve")
    assert mirror.synced
