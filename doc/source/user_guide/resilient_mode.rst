.. _ref_resilient_guide:

.. vale Google.Spacing = NO

Resilient mode
==============

Resilient mode allows an automated setup-and-solve script to continue running
despite failures that would normally halt execution, all while letting you write
standard PyFluent code. Resilient mode works for solver sessions now:

* **Checkpoints and rollback**: specific commands such as ``iterate``,
  ``calculate`` and ``read_case`` are preceded by an automatic case and data
  checkpoint. If such a command fails, the session is restored to that
  checkpoint and the original error is raised.
* **Undo and redo** of settings writes from a journal.
* **Failover**: with a warm pool of standby sessions that are kept up to date
  with the active session, your script keeps running on a standby session when
  the active solver process dies.

Resilient mode does not alter your settings. A value that Fluent rejects raises
the original error unchanged, so your existing ``except`` clauses keep working.

Resilient mode is available for solver sessions that PyFluent launches over
gRPC. It does not apply to sessions you connect to, meshing sessions, or REST
(``HttpSolver``) sessions.


Enable resilient mode
---------------------

Every function that launches a solver session accepts ``resilient_mode`` and
``resilient_config``:

.. code-block:: python

    from ansys.fluent.core import Solver
    from ansys.fluent.core.resilient import PoolConfig, ResilientConfig

    solver = Solver.from_install(resilient_mode=True)

    # The same options apply to launch_fluent, Solver.from_container and
    # Solver.from_pim.
    solver = Solver.from_install(
        resilient_mode=True,
        resilient_config=ResilientConfig(pool=PoolConfig(size=2)),
    )

Once enabled, ``solver.resilient`` gives access to every resilient-mode
feature. :func:`~ansys.fluent.core.resilient.is_resilient` tells whether a session
is resilient, and ``solver.resilient.disable()`` turns resilient mode off.


Checkpoints and rollback
------------------------

With ``auto_checkpoint=True`` (default), resilient mode writes a checkpoint
before each irreversible command once the session has a valid case. If the
command fails and ``auto_rollback=True`` (default), the session is restored to
that checkpoint and the original exception is raised with a note that says
so. ``solver.resilient.last_outcome.rolled_back`` is then ``True``. If the
checkpoint cannot be restored, the note says that instead and ``rolled_back``
is ``False``.

.. code-block:: python

    try:
        solver.settings.solution.run_calculation.calculate()
    except RuntimeError:
        # The session is back at the state before calculate().
        solver.settings.solution.run_calculation.transient_controls.time_step_size.set_state(1e-3)
        solver.settings.solution.run_calculation.calculate()

Named checkpoints can also be written and restored explicitly:

.. code-block:: python

    solver.resilient.checkpoint("initialized")
    solver.settings.solution.run_calculation.iterate(iter_count=100)
    solver.resilient.rollback("initialized")  # or rollback() for the newest one

When resilient mode is enabled on a session that already has a case loaded, it
also writes an ``enabled`` checkpoint. Standbys and failover use this checkpoint
as their starting point, so a failover can succeed without a checkpoint of your
own. Writing it takes time and disk space in proportion to the size of the case.
If it fails, a warning is reported and enabling continues.

Rolling back discards newer checkpoints. Checkpoints are written to a
``<run-id>`` folder in ``CheckpointConfig.directory``, or in
``resilient_checkpoints`` under the current working directory by default. Only
the newest ``CheckpointConfig.keep_last`` checkpoints are kept. Set
``include_data=False`` to write case files only.

When Fluent runs on a host or container that does not share the client's file
system, checkpoints are written to the Fluent working directory instead.

To bound how much a failover has to replay, checkpoints can also be written
periodically. All of these are off by default:

* ``checkpoint_every_ops``: write a checkpoint once this many commands and value
  changes have been recorded since the newest checkpoint.
* ``checkpoint_every_seconds``: write a checkpoint once this many seconds have
  passed since the newest checkpoint.
* ``checkpoint_after_solve``: write a checkpoint after each successful solve.

A failed periodic checkpoint is reported as a warning and does not fail the
command that triggered it.

.. code-block:: python

    config = ResilientConfig(checkpoint_every_ops=500, checkpoint_after_solve=True)


Undo and redo
-------------

Every settings write is journaled together with the previous value:

.. code-block:: python

    solver.settings.setup.models.viscous.model.set_state("laminar")
    solver.resilient.undo()  # restores the previous viscous model
    solver.resilient.redo()  # applies "laminar" again

Undo applies to settings writes only. Commands such as ``iterate`` are reverted
by rolling back to a checkpoint. To capture the previous value, resilient mode
reads each setting before writing it, which costs one extra server round trip
per write. Writes to the whole settings tree are not read back and cannot be
undone.


Failover
--------

Failover needs at least one warm standby session:

.. code-block:: python

    from ansys.fluent.core.resilient import PoolConfig, ResilientConfig

    solver = Solver.from_install(
        resilient_mode=True,
        resilient_config=ResilientConfig(pool=PoolConfig(size=2)),
    )

``PoolConfig.size`` counts the active session, so ``size=2`` launches one
standby with the same launch arguments as the active session.

.. note::

    Each standby is a running Fluent session that uses a license while it is
    warm. Creating a pool with ``size`` greater than 1 emits a
    :class:`~ansys.fluent.core.resilient.ResilientWarning` that says so.

Standbys are kept up to date with the active session. Every settings write and
object change that succeeds on the active session is applied to each standby,
in the same order, in the background, so your script does not wait for the
standbys. Undo, redo and rollback are applied as well. Calls that fail are not
applied, and neither are commands that only produce output, such as
``write_case``, exports and printing.

Solve commands such as ``iterate`` and ``calculate`` are not repeated on the
standbys, because repeating a solve would use as much computing time on each
standby as on the active session. Instead, the standbys are marked out of sync
after a solve and are brought back in sync at the next checkpoint. Take a
checkpoint after a solve if you need to fail over after it. Otherwise, a
failover that would need the solve raises a
:class:`~ansys.fluent.core.resilient.FailoverError` that asks for a checkpoint.

If the active session dies, the next settings call fails over: the standby
first applies the changes it has not applied yet, then takes over, and a
:class:`~ansys.fluent.core.resilient.ResilientFailoverWarning` is emitted. A
read is then repeated on the standby, so your script continues.

A write or command that was running when the session died is not repeated on
the standby, because it may be what made Fluent fail. Its original error is
raised with a note, and the standby has the state from before that call. Run
the call again to apply it on the standby.

A session that stops answering without dying is not detected by default: a
long solve looks the same from the client. To detect a hung session, set
``ResilientConfig.command_heartbeat`` to a number of seconds. While a command
runs, PyFluent checks the server at that interval. If the server is no longer
healthy, the command is not repeated, the next call fails over, and a
``TimeoutError`` is raised for the command. A live server is waited for
however long the command takes.

Failover assumes a single client per session. If other clients may be
connected to the same Fluent, set ``ResilientConfig.single_client=False``.
Then the journal of changes is not used to rebuild a standby, and failover
needs a checkpoint.

A standby that cannot apply a change, for example because it rejects a value,
is out of sync, and a :class:`~ansys.fluent.core.resilient.ResilientWarning`
is emitted. An interrupted solve also puts the standbys out of sync, because
it stopped part way. The next checkpoint brings them back in sync. If a
standby that is out of sync must take over, it is rebuilt from the latest
checkpoint and the changes made since. A standby launched to replace one that
took over is brought up to date the same way.

To wait until every standby applied the changes made so far, call
``solver.resilient.wait_for_standbys()``. It returns whether every standby is
in sync.

Without a standby pool, you can opt in to a cold restart:
``ResilientConfig(cold_restart=True)`` launches a new session when the active
one dies, then rebuilds it from the latest checkpoint and the journal of changes
made since. It is off by default because it is much slower than a standby
takeover. It needs a way to launch Fluent, so use ``PoolConfig.launcher`` or
the launch arguments that were used for the session.

Failover keeps the settings objects you already hold, because they follow the
active session. Other handles, such as field or solution objects obtained
before the failover, still refer to the dead session. Use
``solver.resilient.active_session`` to get the session that is currently in use.

Periodic checkpoints use the same journal. Each new checkpoint lets the journal
be read from that point, and older checkpoints remain available for rollback, so
the journal is not truncated at a checkpoint. This means the journal keeps growing
for the life of the session, which is the trade-off for rollback support.

Keep these points in mind:

* Load your case before enabling resilient mode. The ``enabled`` checkpoint
  written at that point is the starting point for bringing standbys back in
  sync. Take your own checkpoints later as the case changes.
* Failover reroutes ``solver.settings``. Use ``solver.resilient.active_session``
  to reach other services, such as field data, of the session now serving.
* Standbys are launched automatically for sessions that PyFluent launches on
  your machine, directly or in a container. For PIM or remote sessions, or
  sessions that use a file transfer service, pass ``PoolConfig.launch_kwargs``
  or ``PoolConfig.launcher``.
* Exiting ``solver`` exits all the sessions of the pool.

Fluent in a container
~~~~~~~~~~~~~~~~~~~~~

Resilient mode works the same way when Fluent runs in a container:

.. code-block:: python

    from ansys.fluent.core import Solver
    from ansys.fluent.core.resilient import PoolConfig, ResilientConfig

    solver = Solver.from_container(
        resilient_mode=True,
        resilient_config=ResilientConfig(pool=PoolConfig(size=2)),
    )

Each standby is another container, started with the same arguments, so it
mounts the same host folder specified by the ``container_mount_source``
configuration option, or the current working directory by default. Fluent's
working directory in each container is that folder, mounted at the path
specified by ``container_mount_target``
(``/home/container/workdir`` by default).

By default, checkpoints are written to that working directory. They appear on
the host in the mounted folder, and every standby can read them. To write them
elsewhere, give ``CheckpointConfig.directory`` as a path inside the container
that every container can read, such as a folder inside the mounted folder:

.. code-block:: python

    from ansys.fluent.core.resilient import CheckpointConfig

    config = ResilientConfig(
        checkpoint=CheckpointConfig(directory="/home/container/workdir/checkpoints"),
        pool=PoolConfig(size=2),
    )

The folder must already exist. A host path does not work, because Fluent writes
the files from inside the container. Checkpoints in a container are not deleted
when more than ``CheckpointConfig.keep_last`` are written.

Files that your script reads, such as case files, must be in the mounted folder
so that the standbys can read them too.


Event listeners and logging
---------------------------

Register a listener to react to what resilient mode does:

.. code-block:: python

    def show(event):
        print(f"[{event.kind.value}] {event.message}")

    solver.resilient.on_event(show)

Each event has one of the kinds listed in
:class:`~ansys.fluent.core.resilient.EventKind`: ``CHECKPOINT``, ``ROLLBACK``,
``UNDO``, ``REDO``, ``FAILOVER``, ``PROCESS_EXITED`` and ``WRITE_MISMATCH``. The
same information is logged on the ``ansys.resilient`` logger, and
``solver.resilient.journal.to_script()`` returns the journal as plain data.

If resilient mode cannot do something it normally does, for example when an
automatic checkpoint fails, it emits a
:class:`~ansys.fluent.core.resilient.ResilientWarning`.


Optional safety checks
----------------------

Three checks are on by default. Each one costs time or adds a round trip to every
call, so you can turn one off in :class:`~ansys.fluent.core.resilient.ResilientConfig`
if the cost matters more than the check:

* ``check_bounds`` reads the ``min`` and ``max`` attributes of a numeric
  setting before writing it. A value outside those limits raises ``ValueError``
  before anything is sent to the server, and it is not journaled. Set
  ``check_bounds=False`` to let the server decide instead. Each numeric write
  costs one extra round trip while the check is on. If the limits cannot be read,
  the write is sent and the server decides.
* ``verify_writes`` reads a setting back after each write. If the server
  stored a different value, for example after rounding, the event
  ``WRITE_MISMATCH`` is emitted and a ``ResilientWarning`` is issued. The
  requested value is not changed. Set ``verify_writes=False`` to skip the read-back.
* ``watch_process`` checks, before each call, whether the local Fluent
  process has exited. If it has, resilient mode fails over before the call runs.
  This is a check before each call, not a background monitor, so an exit between
  calls is detected on the next call. Detection is best effort: on Linux a crashed
  process that has not been reaped may still look alive, on Windows an exited
  process can still be reported as running, and on platforms where the process
  state cannot be determined the check does nothing. The check also does nothing
  for containers. Set ``watch_process=False`` to skip it.

.. code-block:: python

    config = ResilientConfig(check_bounds=False, verify_writes=True, watch_process=False)


Telemetry and transcript
------------------------

Resilient mode can report what it does, so you can see calls and failovers in
your own monitoring:

* ``session.resilient.on_call(listener)`` calls ``listener`` with a
  :class:`~ansys.fluent.core.resilient.CallRecord` after each recorded call. The
  record gives the kind of call, the setting path, whether it succeeded, its
  duration, any error, whether it failed over, and the transcript lines the
  server printed during the call.
* ``session.resilient.on_event(listener)`` reports the events that resilient
  mode emits, such as checkpoints and failovers.
* The session transcript is attached to each call record by default. Set
  ``ResilientConfig(transcript=False)`` to turn this off. Resilient mode starts
  the transcript stream if it is not already running. Once started, the stream
  echoes to standard output until the session ends, even if you disabled
  ``start_transcript``.

To export these as OpenTelemetry spans, install the optional extra and register
the bridge:

.. code-block:: python

    # pip install "ansys-fluent-core[telemetry]"
    from ansys.fluent.core.resilient.telemetry import OpenTelemetryBridge

    bridge = OpenTelemetryBridge()
    session.resilient.on_call(bridge.on_call)
    session.resilient.on_event(bridge.on_event)

Each call becomes a span named ``fluent.<kind>``, and each event becomes a
zero-duration span named ``resilient.<kind>``. A failed call sets the span
status to ``ERROR``. The bridge uses the tracer from the OpenTelemetry API, so
your application configures the exporter.


Configuration reference
-----------------------

.. list-table::
   :header-rows: 1

   * - Option
     - Default
     - Description
   * - ``auto_checkpoint``
     - ``True``
     - Checkpoint before irreversible commands.
   * - ``auto_rollback``
     - ``True``
     - Restore that checkpoint when the command fails.
   * - ``journal_max_ops``
     - ``10000``
     - Maximum number of journaled operations kept in memory.
   * - ``checkpoint``
     - ``CheckpointConfig()``
     - ``directory``, ``keep_last`` (``5``) and ``include_data`` (``True``).
   * - ``pool``
     - ``PoolConfig()``
     - ``size`` (``1``, no standby), ``launch_kwargs`` and ``launcher``.
   * - ``command_heartbeat``
     - ``None``
     - Seconds before a running command is checked; a dead server fails over.
   * - ``single_client``
     - ``True``
     - Set to ``False`` when other clients may change the session.
   * - ``checkpoint_every_ops``
     - ``None``
     - Checkpoint after this many recorded operations (off).
   * - ``checkpoint_every_seconds``
     - ``None``
     - Checkpoint after this many seconds (off).
   * - ``checkpoint_after_solve``
     - ``False``
     - Checkpoint after each successful solve.
   * - ``cold_restart``
     - ``False``
     - Without a pool, launch a new session and rebuild it when the active one dies.
   * - ``check_bounds``
     - ``True``
     - Reject numeric values outside the setting's ``min`` and ``max`` before writing.
   * - ``verify_writes``
     - ``True``
     - Read each write back and report a ``WRITE_MISMATCH`` event if the value differs.
   * - ``watch_process``
     - ``True``
     - Fail over before a call if the local Fluent process has exited.
   * - ``transcript``
     - ``True``
     - Attach the server's transcript lines to each ``CallRecord``.
