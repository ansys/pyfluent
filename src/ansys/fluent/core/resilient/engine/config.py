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

"""Configuration of resilient mode."""

from __future__ import annotations

from dataclasses import dataclass, field
import os
from typing import Any, Callable
import warnings

from .exceptions import ResilientWarning


@dataclass
class CheckpointConfig:
    """Where and how checkpoints are written.

    Parameters
    ----------
    directory : str or os.PathLike, optional
        Directory for checkpoint files. For a server that shares the client file
        system, the default is ``resilient_checkpoints/<run-id>`` under the
        current working directory. For a remote or containerized server, the
        default is the server working directory (for a container, the folder
        mounted into it), and a directory you give is a path on the server (for
        a container, a path inside it). It must already exist, and every standby
        session must be able to read it.
    keep_last : int, optional
        Number of most recent checkpoints to keep. Older ones are deleted when the
        client can reach the files. The default is ``5``.
    include_data : bool, optional
        Whether to include solution data when the product supports it. The
        default is ``True``.
    """

    directory: str | os.PathLike | None = None
    keep_last: int = 5
    include_data: bool = True

    def __post_init__(self):
        if self.keep_last < 1:
            raise ValueError(f"keep_last must be at least 1, got {self.keep_last}.")


@dataclass
class PoolConfig:
    """Warm standby sessions used for failover.

    Each standby is a full session, so it holds its own license while it is
    warm. A warning is issued when ``size`` is greater than ``1``.

    Parameters
    ----------
    size : int, optional
        Total number of sessions: one active session plus ``size - 1`` warm
        standbys. The default is ``1`` (no standbys, no failover).
    launch_kwargs : dict, optional
        Keyword arguments for the product's launch function, used to start
        standbys. When omitted, standbys reuse the arguments that launched the
        active session if they are known.
    launcher : callable, optional
        Zero-argument callable that returns a new session. Takes precedence over
        ``launch_kwargs``.
    """

    size: int = 1
    launch_kwargs: dict[str, Any] | None = None
    launcher: Callable[[], Any] | None = None

    def __post_init__(self):
        if self.size < 1:
            raise ValueError(f"Pool size must be at least 1, got {self.size}.")
        if self.size > 1:
            warnings.warn(
                f"A pool of {self.size} sessions keeps {self.size - 1} standby "
                "session(s) running, and each one uses a license while it is warm.",
                ResilientWarning,
                stacklevel=3,
            )


@dataclass
class ResilientConfig:
    """Configuration of resilient mode.

    Parameters
    ----------
    auto_checkpoint : bool, optional
        Whether to write a checkpoint before each irreversible command (for
        example ``iterate`` or ``read_case``). The default is ``True``.
    auto_rollback : bool, optional
        Whether to restore that checkpoint when the irreversible command fails.
        The original error is raised afterwards in either case. The default is
        ``True``.
    journal_max_ops : int, optional
        Maximum number of operations kept in the journal. The default is
        ``10000``.
    checkpoint : CheckpointConfig, optional
        Checkpoint location and retention.
    pool : PoolConfig, optional
        Warm standby sessions for failover.
    command_heartbeat : float, optional
        Seconds a command may run before the server is checked. If the server
        has stopped responding, the call is abandoned and the session fails over
        without repeating the call. If it still responds, the command is waited
        for. The default is ``None``, which does not check during a command.
    single_client : bool, optional
        Whether the session has only this client. When ``False``, a standby is
        only rebuilt from a checkpoint, never from the journal alone, because
        another client may have changed the session. The default is ``True``.
    checkpoint_every_ops : int, optional
        Write a checkpoint after this many commands and changes have been
        recorded since the newest checkpoint. The default is ``None``, which
        writes no periodic checkpoints. This bounds the journal that a failover
        must replay.
    checkpoint_every_seconds : float, optional
        Write a checkpoint when this many seconds have passed since the last
        checkpoint, checked after each command. The default is ``None``, which
        disables the time trigger.
    checkpoint_after_solve : bool, optional
        Write a checkpoint after each successful solve. A solve cannot be
        replayed on a standby or during a failover, so a checkpoint after it is
        the only way to recover past it without losing the solve. The default
        is ``False``.
    cold_restart : bool, optional
        Without a warm standby pool, start a new session when the active one
        fails, and rebuild it from the newest checkpoint and the journal. This
        is slower than a standby takeover and needs a way to launch sessions
        (see ``pool.launch_kwargs``). The default is ``False``, so a single
        session that fails raises an error instead of being replaced.
    check_bounds : bool, optional
        Check a numeric value against the minimum and maximum of its setting
        before writing it. A value outside the range raises ``ValueError`` and
        is not written or journaled. This costs one extra server call per
        numeric write. If the server does not report the bounds, the write is
        not blocked. The default is ``True``.
    verify_writes : bool, optional
        Read back each written value and report a ``WRITE_MISMATCH`` event and a
        warning if the server stored something else, for example after rounding
        or coercion. Numbers are compared with a small relative tolerance. This
        costs one extra server call per write. The default is ``True``.
    watch_process : bool, optional
        Check, before each settings call, whether the local Fluent process is
        still running. If it has exited, the session fails over without sending
        the call to the dead process. This applies only to local sessions and
        only detects an exit before a call, not while a call is running. The
        default is ``True``.
    transcript : bool, optional
        Keep the product transcript lines received during each settings call,
        so that they can be read from the :class:`CallRecord` passed to
        ``on_call`` listeners. The transcript is started if it is not already
        streaming, and it is not stored anywhere else. The default is ``True``.
    """

    auto_checkpoint: bool = True
    auto_rollback: bool = True
    journal_max_ops: int = 10_000
    checkpoint: CheckpointConfig = field(default_factory=CheckpointConfig)
    pool: PoolConfig = field(default_factory=PoolConfig)
    command_heartbeat: float | None = None
    single_client: bool = True
    checkpoint_every_ops: int | None = None
    checkpoint_every_seconds: float | None = None
    checkpoint_after_solve: bool = False
    cold_restart: bool = False
    check_bounds: bool = True
    verify_writes: bool = True
    watch_process: bool = True
    transcript: bool = True

    def __post_init__(self):
        if self.journal_max_ops < 1:
            raise ValueError("journal_max_ops must be at least 1.")
        if self.command_heartbeat is not None and self.command_heartbeat <= 0:
            raise ValueError("command_heartbeat must be positive.")
        if self.checkpoint_every_ops is not None and self.checkpoint_every_ops < 1:
            raise ValueError("checkpoint_every_ops must be at least 1.")
        if (
            self.checkpoint_every_seconds is not None
            and self.checkpoint_every_seconds <= 0
        ):
            raise ValueError("checkpoint_every_seconds must be positive.")
