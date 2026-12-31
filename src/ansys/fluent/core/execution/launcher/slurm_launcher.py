# Copyright (C) 2021 - 2026 Synopsys, Inc. and ANSYS, Inc. All rights reserved.
# SPDX-License-Identifier: MIT
#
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

"""Provides a module for launching Fluent within a Slurm environment.

Examples
--------
Note that the keys ``scheduler_headnode``, ``scheduler_queue`` and ``scheduler_account``
are optional and should be specified in a similar manner to Fluent's scheduler options.

>>> slurm = pyfluent.launch_fluent(
...   scheduler_options={
...     "scheduler": "slurm",
...     "scheduler_headnode": "<headnode>",
...     "scheduler_queue": "<queue>",
...     "scheduler_account": "<account>"
...   },
...   additional_arguments="-t16 -cnf=m1:8,m2:8",
... )
>>> type(slurm)
<class 'ansys.fluent.core.execution.launcher.slurm_launcher.SlurmFuture'>
>>> slurm.pending(), slurm.running(), slurm.done() # before Fluent is launched
(True, False, False)
>>> slurm.pending(), slurm.running(), slurm.done() # after Fluent is launched
(False, True, False)
>>> session = slurm.result()
>>> type(session)
<class 'ansys.fluent.core.solver.session.solver.Solver'>
>>> session.exit()
>>> slurm.pending(), slurm.running(), slurm.done()
(False, False, True)

# Callable slurm launcher

>>> from ansys.fluent.core.execution.launcher.launcher import create_launcher
>>> from ansys.fluent.core.execution.launcher.launch_options import LaunchMode, FluentMode

>>> slurm_meshing_launcher = create_launcher(LaunchMode.SLURM, mode=FluentMode.MESHING)
>>> slurm_meshing_session = slurm_meshing_launcher()

>>> slurm_solver_launcher = create_launcher(LaunchMode.SLURM)
>>> slurm_solver_session = slurm_solver_launcher()
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from concurrent.futures import Future, ThreadPoolExecutor
import logging
from pathlib import Path
import shutil
import subprocess
import time
from types import TracebackType
from typing import TYPE_CHECKING, Generic, TypedDict
from warnings import warn

from typing_extensions import Self, TypeVar, Unpack

from ansys.fluent.core._type_checking import no_runtime_type_check
from ansys.fluent.core._types import LauncherArgsBase, PathType
from ansys.fluent.core.connectivity.file_transfer_service import FileTransferStrategy
from ansys.fluent.core.diagnostics.exceptions import InvalidArgument
from ansys.fluent.core.execution.launcher.error_warning_messages import (
    CERTIFICATES_FOLDER_NOT_PROVIDED_AT_LAUNCH,
)
from ansys.fluent.core.execution.launcher.launch_options import (
    FluentMode,
    UIMode,
    _get_argvals_and_session,
    get_remote_grpc_options,
)
from ansys.fluent.core.execution.launcher.launcher_utils import (
    _await_fluent_launch,
    _build_case_data_arguments,
    _build_journal_argument,
    _get_subprocess_kwargs_for_fluent,
    _validate_lightweight_with_case_data,
    _validate_lightweight_with_journal,
    _warn_if_cwd_may_trigger_cmd_unc_fallback,
)
from ansys.fluent.core.execution.launcher.process_launch_string import (
    _generate_launch_string,
)
from ansys.fluent.core.execution.launcher.server_info import _get_server_info_file_names
from ansys.fluent.core.module_config import config

if TYPE_CHECKING:
    from ansys.fluent.core.execution.launcher.launcher import SlurmSchedulerOptions
    from ansys.fluent.core.meshing.session.meshing import Meshing
    from ansys.fluent.core.meshing.session.pure_meshing import PureMeshing
    from ansys.fluent.core.solver.session.solver import Solver
    from ansys.fluent.core.solver.session.solver_aero import SolverAero
    from ansys.fluent.core.solver.session.solver_icing import SolverIcing

logger: logging.Logger = logging.getLogger("pyfluent.launcher")


def _get_slurm_job_id(proc: subprocess.Popen):
    prefix = "Submitted batch job"
    for line in proc.stdout:
        if line.startswith(prefix.encode()):
            line = line.decode().removeprefix(prefix).strip()
            # if the configuration setting 'launch_fluent_stdout' is None,
            # close proc.stdout after reading the slurm job id to avoid hang in some systems
            if config.launch_fluent_stdout is None and proc.stdout is not None:
                proc.stdout.close()
            return int(line)


_slurm_unavailable_in_current_machine_clause = (
    " as either Slurm is not available in the current (client) machine or the configuration setting"
    " 'use_slurm_from_current_machine' is False."
)


class _SlurmWrapper:
    """A class wrapping Slurm commands."""

    @staticmethod
    def is_available() -> bool:
        """Check whether Slurm is available.

        Returns
        -------
        bool
            ``True`` if Slurm is available, otherwise ``False``.
        """
        return (
            shutil.which("sinfo") is not None and len(_SlurmWrapper.list_queues()) > 0
        )

    @staticmethod
    def use_slurm() -> bool:
        """Check whether to use Slurm from the current machine.

        Returns
        -------
        bool
            ``True`` if Slurm from the current machine will be used, otherwise ``False``.
        """

        return config.use_slurm_from_current_machine and _SlurmWrapper.is_available()

    @staticmethod
    def check_and_raise_slurm_not_used_error(msg: str) -> None:
        """Raise RuntimeError if Slurm is not used from the current machine.

        Parameters
        ----------
        msg : str
            Error message prefix.

        Raises
        ------
        RuntimeError
            If Slurm is not used from the current machine.
        """
        if not _SlurmWrapper.use_slurm():
            raise RuntimeError(msg + _slurm_unavailable_in_current_machine_clause)

    @staticmethod
    def list_queues() -> list[str]:
        """Return list of queues.

        Returns
        -------
        list[str]
        List of queues.
        """
        out = subprocess.check_output(["sinfo", "--format=%P", "--noheader"])
        queues = out.decode().strip().split()
        queues = [q.removesuffix("*") for q in queues]
        return queues

    @staticmethod
    def get_state(job_id: int) -> str:
        """Return state of a job.

        Parameters
        ----------
        job_id : int
            Job id.

        Returns
        -------
        str
            Any of ``""``, ``"RUNNING"``, ``"CANCELLED"`` or ``"COMPLETED"``.
        """
        out = subprocess.check_output(["squeue", "-j", f"{job_id}", "-o", '"%T"', "-h"])
        return out.decode().strip().strip('"')

    @staticmethod
    def cancel(job_id: int) -> None:
        """Cancel a job.

        Parameters
        ----------
        job_id : int
            Job id.
        """
        subprocess.run(["scancel", f"{job_id}"])


SessionT = TypeVar(
    "SessionT",
    bound="Meshing | PureMeshing | Solver | SolverIcing | SolverAero",
    default="Meshing | PureMeshing | Solver | SolverIcing | SolverAero",
)


class SlurmFuture(Generic[SessionT]):
    """Encapsulates asynchronous launch of Fluent within a Slurm environment.

    The interface is similar to Python's
    `future object <https://docs.python.org/3/library/asyncio-future.html#future-object>`_.
    """

    def __init__(self, future: "Future[SessionT]", job_id: int) -> None:
        """Initialize SlurmFuture."""
        self._future = future
        self._job_id = job_id

    def __enter__(self) -> Self:
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_val: BaseException | None,
        exc_tb: TracebackType | None,
    ) -> None:
        self.cancel()

    def _get_state(self) -> str:
        return _SlurmWrapper.get_state(self._job_id)

    def _cancel(self):
        _SlurmWrapper.cancel(self._job_id)

    def cancel(self, timeout: int = 60) -> bool:
        """Attempt to cancel the Fluent launch within timeout seconds.

        Parameters
        ----------
        timeout : int, optional
            timeout in seconds, by default 60

        Returns
        -------
        bool
            ``True`` if the Fluent launch is successfully cancelled, otherwise ``False``.

        Raises
        ------
        RuntimeError
            If Slurm job cannot be cancelled from client
        """
        _SlurmWrapper.check_and_raise_slurm_not_used_error(
            "Cannot cancel Slurm job from client"
        )
        if self.done():
            return False
        self._cancel()
        for _ in range(timeout):
            if self._get_state() in ["", "CANCELLED"]:
                return True
            time.sleep(1)
        return False

    def running(self) -> bool:
        """Return ``True`` if Fluent is currently running, otherwise ``False``.

        Returns
        -------
        bool
            ``True`` if Fluent is currently running, otherwise ``False``.

        Raises
        ------
        RuntimeError
            If Slurm job state cannot be obtained from client
        """
        _SlurmWrapper.check_and_raise_slurm_not_used_error(
            "Cannot get Slurm job state from client"
        )
        return self._get_state() == "RUNNING" and self._future.done()

    def pending(self) -> bool:
        """Return ``True`` if the Fluent launch is currently waiting for Slurm
        allocation or Fluent is being launched, otherwise ``False``.

        Returns
        -------
        bool
            ``True`` if the Fluent launch is currently waiting for Slurm
            allocation or Fluent is being launched, otherwise ``False``.

        Raises
        ------
        RuntimeError
            If Slurm job state cannot be obtained from client
        """
        _SlurmWrapper.check_and_raise_slurm_not_used_error(
            "Cannot get Slurm job state from client"
        )
        return self._future.running()

    def done(self) -> bool:
        """Return ``True`` if the Fluent launch was successfully cancelled or Fluent was
        finished running, otherwise ``False``.

        Returns
        -------
        bool
            ``True`` if the Fluent launch was successfully cancelled or Fluent was
            finished running, otherwise ``False``.

        Raises
        ------
        RuntimeError
            If Slurm job state cannot be obtained from client
        """
        _SlurmWrapper.check_and_raise_slurm_not_used_error(
            "Cannot get Slurm job state from client"
        )
        return self._get_state() in ["", "CANCELLED", "COMPLETED"]

    # ``SessionT`` is bound to session classes that are imported only under
    # TYPE_CHECKING, so a runtime checker cannot resolve the return hint.
    @no_runtime_type_check
    def result(self, timeout: int | None = None) -> SessionT:
        """Return the session instance corresponding to the Fluent launch. If Fluent
        hasn't yet launched, then this method will wait up to timeout seconds. If Fluent
        hasn't launched in timeout seconds, then a TimeoutError will be raised. If
        timeout is not specified or None, there is no limit to the wait time.

        If the Fluent launch raised an exception, this method will raise the same exception.

        Parameters
        ----------
        timeout : int, optional
            timeout in seconds

        Returns
        -------
        :obj:`~typing.Union` [:class:`Meshing<ansys.fluent.core.meshing.session.meshing.Meshing>`, \
        :class:`~ansys.fluent.core.meshing.session.pure_meshing.PureMeshing`, \
        :class:`~ansys.fluent.core.solver.session.solver.Solver`, \
        :class:`~ansys.fluent.core.solver.session.solver_icing.SolverIcing`, \
        :class:`~ansys.fluent.core.solver.session.solver_aero.SolverAero`]
            The session instance corresponding to the Fluent launch.
        """
        return self._future.result(timeout)

    def exception(self, timeout: int | None = None) -> BaseException | None:
        """Return the exception raised by the Fluent launch. If Fluent hasn't yet
        launched, then this method will wait up to timeout seconds. If Fluent hasn't
        launched in timeout seconds, then a TimeoutError will be raised. If timeout is
        not specified or None, there is no limit to the wait time.

        If the Fluent launch completed without raising, None is returned.

        Parameters
        ----------
        timeout : int, optional
            timeout in seconds

        Returns
        -------
        BaseException or None
            The exception raised by the Fluent launch, or ``None`` if the launch
            succeeded.
        """
        return self._future.exception(timeout)

    def add_done_callback(self, fn: "Callable[[Future[SessionT]], object]") -> None:
        """Attaches the callable function. The function will be called, with the
        underlying :class:`concurrent.futures.Future` as its only argument, when the
        Fluent launch finishes. Call ``result()`` on it to get the session.

        Parameters
        ----------
        fn : Callable[[Future], object]
            Callback function.
        """
        self._future.add_done_callback(fn)


class SlurmLauncherArgs(LauncherArgsBase, TypedDict, total=False):
    """TypedDict for SlurmLauncher arguments."""

    mode: FluentMode | str | None
    """Launch mode of Fluent to point to a specific session type."""
    journal_file_names: None | str | list[str]
    """The string path to a Fluent journal file or a list of such paths. Fluent executes the
    journals. The default is ``None``.
    """
    env: Mapping[str, object] | None
    """Mapping to modify environment variables in Fluent. Values are converted with
    ``str()``. The default is ``None``.
    """
    case_file_name: "PathType | None"
    """Name of the case file to read into the
    Fluent session. The default is ``None``.
    """
    case_data_file_name: "PathType | None"
    """Name of the case data file. If names of both a case file and case data file are provided, they are read into the Fluent session."""
    lightweight_mode: bool | None
    """Whether to run in lightweight mode. In lightweight mode, the lightweight settings are read into the
    current Fluent solver session. The mesh is read into a background Fluent solver session,
    which replaces the current Fluent solver session once the mesh is read and the lightweight settings
    made by the user in the current Fluent solver session have been applied in the background Fluent
    solver session. This is all orchestrated by PyFluent and requires no special usage.
    This parameter is used only when ``case_file_name`` is provided. The default is ``False``.
    """
    py: bool | None
    """Pass ``True`` to request Python mode. By default, the launcher deactivates the mode."""
    cwd: "PathType | None"
    """Working directory for the Fluent client."""
    fluent_path: "PathType | None"
    """User provided Fluent installation path."""
    topy: bool | str | None
    """A boolean flag to write the equivalent Python journal(s) from the journal(s) passed.
    Can optionally take the file name of the new python journal file.
    """
    file_transfer_service: FileTransferStrategy | None
    """Service for uploading and downloading files to/from the Fluent server."""
    scheduler_options: SlurmSchedulerOptions | None
    """Dictionary containing scheduler options. Default is None.

    Currently only the Slurm scheduler is supported. The ``scheduler_options``
    dictionary must be of the form ``{"scheduler": "slurm",
    "scheduler_headnode": "<headnode>", "scheduler_queue": "<queue>",
    "scheduler_account": "<account>"}``. The keys ``scheduler_headnode``,
    ``scheduler_queue`` and ``scheduler_account`` are optional and should be
    specified in a similar manner to Fluent's scheduler options.
    """
    certificates_folder: str | None
    """Path to the folder containing TLS certificates for Fluent's gRPC server. When launching a remote Fluent instance you must set **either** this argument (or the ``ANSYS_GRPC_CERTIFICATES`` environment variable) **or** set ``insecure_mode=True`` (not recommended). ``certificates_folder`` and ``insecure_mode`` are mutually exclusive."""
    insecure_mode: bool
    """If True, Fluent's gRPC server will be started in insecure mode without TLS. Provide this only when ``certificates_folder`` (or ``ANSYS_GRPC_CERTIFICATES``) is not set; the two are mutually exclusive. This mode is not recommended. For more details on the implications and usage of insecure mode, refer to the Fluent documentation.
    """


class SlurmLauncher:
    """Instantiates Fluent session within a Slurm environment."""

    def __init__(
        self,
        **kwargs: Unpack[SlurmLauncherArgs],
    ):
        """Launch Fluent session in standalone mode.

        Parameters
        ----------
        mode : FluentMode
            Launch mode of Fluent to point to a specific session type.
        ui_mode : UIMode or str, optional
            Defines the user interface mode for Fluent. Accepts either a :class:`~ansys.fluent.core.execution.launcher.launch_options.UIMode` value
            or a corresponding string such as ``"no_gui"``, ``"hidden_gui"``, or ``"gui"``.
        graphics_driver : FluentWindowsGraphicsDriver or FluentLinuxGraphicsDriver
            Graphics driver of Fluent. Options are the values of the
            :class:`~ansys.fluent.core.execution.launcher.launch_options.FluentWindowsGraphicsDriver` enum in Windows or the values of the
            :class:`~ansys.fluent.core.execution.launcher.launch_options.FluentLinuxGraphicsDriver` enum in Linux.
        product_version : FluentVersion or str or float or int, optional
            Version of Ansys Fluent to launch. To use Fluent version 2025 R1, pass
            ``FluentVersion.v251``, ``"25.1.0"``, ``"25.1"``, ``25.1``, or ``251``.
            The default is ``None``, in which case the newest installed version is used.
        dimension : Dimension or int, optional
            Geometric dimensionality of the Fluent simulation. The default is ``None``,
            in which case ``Dimension.THREE`` is used. Options are either the values of the
            ``Dimension`` enum (``Dimension.TWO`` or ``Dimension.THREE``) or any of ``2`` and ``3``.
        precision : Precision or str, optional
            Floating point precision. The default is ``None``, in which case ``Precision.DOUBLE``
            is used. Options are either the values of the ``Precision`` enum (``Precision.SINGLE``
            or ``Precision.DOUBLE``) or any of ``"double"`` and ``"single"``.
        processor_count : int, optional
            Number of processors. The default is ``None``, in which case ``1``
            processor is used.  In job scheduler environments the total number of
            allocated cores is clamped to value of ``processor_count``.
        journal_file_names : str or list of str, optional
            The string path to a Fluent journal file or a list of such paths. Fluent executes the
            journals. The default is ``None``.
        start_timeout : int, optional
            Maximum allowable time in seconds for connecting to the Fluent
            server. The default is ``-1``, meaning PyFluent waits indefinitely for
            Fluent to launch in Slurm environment.
        additional_arguments : str, optional
            Additional arguments to send to Fluent as a string in the same
            format they are normally passed to Fluent on the command line.
        env : dict[str, str], optional
            Mapping to modify environment variables in Fluent. The default
            is ``None``.
        cleanup_on_exit : bool, optional
            Whether to shut down the connected Fluent session when PyFluent is
            exited, or the ``exit()`` method is called on the session instance,
            or if the session instance becomes unreferenced. The default is ``True``.
        start_transcript : bool, optional
            Whether to start streaming the Fluent transcript in the client. The
            default is ``True``. You can stop and start the streaming of the
            Fluent transcript subsequently via the method calls, ``transcript.start()``
            and ``transcript.stop()`` on the session object.
        case_file_name : :class:`os.PathLike` or str, optional
            Path to an existing case file to read without data. Mutually exclusive
            with ``case_data_file_name``. The default is ``None``.
        case_data_file_name : :class:`os.PathLike` or str, optional
            Path to an existing case file to read with its data file. The data
            file must be in the same directory and share the same name, except
            for the .dat extension instead of .cas. Both files must exist.
            Mutually exclusive with ``case_file_name``.
        lightweight_mode : bool, optional
            Whether to run in lightweight mode. In lightweight mode, the lightweight settings are read into the
            current Fluent solver session. The mesh is read into a background Fluent solver session,
            which replaces the current Fluent solver session once the mesh is read and the lightweight settings
            made by the user in the current Fluent solver session have been applied in the background Fluent
            solver session. This is all orchestrated by PyFluent and requires no special usage.
            This parameter is used only when ``case_file_name`` is provided. The default is ``False``.
        py : bool, optional
            Pass ``True`` to request Python mode. By default, the launcher deactivates the mode.
        gpu : bool, optional
            If True, Fluent will start with GPU Solver.
        cwd : :class:`os.PathLike` or str, optional
            Working directory for the Fluent client.
        fluent_path: :class:`os.PathLike` or str, optional
            User provided Fluent installation path.
        topy : bool or str, optional
            A boolean flag to write the equivalent Python journal(s) from the journal(s) passed.
            Can optionally take the file name of the new python journal file.
        start_watchdog : bool, optional
            When ``cleanup_on_exit`` is True, ``start_watchdog`` defaults to True,
            which means an independent watchdog process is run to ensure
            that any local GUI-less Fluent sessions started by PyFluent are properly closed (or killed if frozen)
            when the current Python process ends.
        scheduler_options : dict, optional
            Dictionary containing scheduler options. Default is None.

            Currently only the Slurm scheduler is supported. The ``scheduler_options``
            dictionary must be of the form ``{"scheduler": "slurm",
            "scheduler_headnode": "<headnode>", "scheduler_queue": "<queue>",
            "scheduler_account": "<account>"}``. The keys ``scheduler_headnode``,
            ``scheduler_queue`` and ``scheduler_account`` are optional and should be
            specified in a similar manner to Fluent's scheduler options.
        file_transfer_service : optional
            File transfer service for uploading and downloading files to and from the server.
        certificates_folder : str, optional
            Path to the folder containing TLS certificates for Fluent's gRPC server. When launching a remote Fluent
            instance you must set **either** this argument (or the ``ANSYS_GRPC_CERTIFICATES`` environment variable)
            **or** set ``insecure_mode=True`` (not recommended).
            ``certificates_folder`` and ``insecure_mode`` are mutually exclusive.
        insecure_mode : bool, optional
            If True, Fluent's gRPC server will be started in insecure mode without TLS. Provide only this when
            ``certificates_folder`` (or ``ANSYS_GRPC_CERTIFICATES``) is not set; the two are mutually exclusive.
            This mode is not recommended. For more details on the implications and usage of insecure mode,
            refer to the Fluent documentation.

        Returns
        -------
        :obj:`~typing.Union` [:class:`Meshing<ansys.fluent.core.meshing.session.meshing.Meshing>`, \
        :class:`~ansys.fluent.core.meshing.session.pure_meshing.PureMeshing`, \
        :class:`~ansys.fluent.core.solver.session.solver.Solver`, \
        :class:`~ansys.fluent.core.solver.session.solver_icing.SolverIcing`, \
        :class:`~ansys.fluent.core.solver.session.solver_aero.SolverAero`, dict]
            Session object or configuration dictionary if ``dry_run = True``.

        Raises
        ------
        ValueError
            If neither ``certificates_folder`` nor ``insecure_mode`` is set, or if both ``certificates_folder`` and ``insecure_mode`` are provided.

        Notes
        -----
        Job scheduler environments such as SLURM, LSF, and PBS, allocate resources and compute nodes.
        The allocated machines and core counts are queried from the scheduler environment and
        passed to Fluent.
        """
        from ansys.fluent.core import config

        certificates_folder: str | None = kwargs.get("certificates_folder")
        insecure_mode: bool = kwargs.get("insecure_mode", False)
        file_transfer_service: FileTransferStrategy | None = kwargs.get(
            "file_transfer_service"
        )
        ui_mode = kwargs.get("ui_mode")
        certificates_folder, insecure_mode = get_remote_grpc_options(
            certificates_folder, insecure_mode
        )
        if certificates_folder is None and not insecure_mode:
            raise ValueError(CERTIFICATES_FOLDER_NOT_PROVIDED_AT_LAUNCH)

        if not _SlurmWrapper.is_available():
            logger.debug(
                "Slurm is not available in or not used from the client machine. "
                "Job query/control from client will not be possible."
            )
        argvals = {name: kwargs.get(name) for name in SlurmLauncherArgs.__annotations__}
        self._argvals, self._new_session = _get_argvals_and_session(argvals)
        self.file_transfer_service = file_transfer_service

        # case_data_file_name is not supported in meshing mode.
        if FluentMode.is_meshing(self._argvals.get("mode")) and self._argvals.get(
            "case_data_file_name"
        ):
            raise InvalidArgument("Case and data file cannot be read in meshing mode.")

        # Validate lightweight_mode + journal_file_names combination
        # If incompatible, disable lightweight_mode and warn user
        should_disable, warning_msg = _validate_lightweight_with_journal(
            self._argvals.get("lightweight_mode"),
            self._argvals.get("journal_file_names"),
        )
        if should_disable:
            warn(warning_msg, UserWarning)
            self._argvals["lightweight_mode"] = False

        # Validate lightweight_mode + case_data_file_name combination
        # If incompatible, disable lightweight_mode and warn user
        should_disable, warning_msg = _validate_lightweight_with_case_data(
            self._argvals.get("lightweight_mode"),
            self._argvals.get("case_data_file_name"),
        )
        if should_disable:
            warn(warning_msg, UserWarning)
            self._argvals["lightweight_mode"] = False

        if config.show_fluent_gui:
            ui_mode = UIMode.GUI
        self._argvals["ui_mode"] = UIMode(ui_mode)
        if self._argvals["start_timeout"] is None:
            self._argvals["start_timeout"] = -1
        if self._argvals["scheduler_options"]:
            if "scheduler" not in self._argvals["scheduler_options"]:
                raise InvalidArgument(
                    "The scheduler must be specified within scheduler options."
                )
            elif self._argvals["scheduler_options"]["scheduler"] != "slurm":
                raise InvalidArgument("Only slurm is supported as scheduler.")
            queue = self._argvals["scheduler_options"].get("scheduler_queue")
            if queue is not None and _SlurmWrapper.use_slurm():
                queues = _SlurmWrapper.list_queues()
                if queue not in queues:
                    raise InvalidArgument(
                        f"""Slurm queue is not valid. Valid queues are "{'", "'.join(queues)}"."""
                    )

    def _prepare(self):
        server_info_file_name_for_server, server_info_file_name_for_client = (
            _get_server_info_file_names(use_tmpdir=False)
        )
        self._server_info_file_name = server_info_file_name_for_client
        self._argvals.update(self._argvals["scheduler_options"])
        launch_cmd = _generate_launch_string(
            self._argvals,
            server_info_file_name_for_server,
        )

        self._sifile_last_mtime = Path(self._server_info_file_name).stat().st_mtime
        kwargs = _get_subprocess_kwargs_for_fluent(self._argvals["env"], self._argvals)

        # Add case/data files via CLI
        launch_cmd += _build_case_data_arguments(
            self._argvals.get("case_file_name"),
            self._argvals.get("case_data_file_name"),
            self._argvals.get("cwd"),
        )
        launch_cmd += _build_journal_argument(
            self._argvals["topy"], self._argvals["journal_file_names"]
        )
        launch_cmd += ' -setenv="FLUENT_ALLOW_REMOTE_GRPC_CONNECTION=1"'
        if self._argvals["insecure_mode"]:
            launch_cmd += " -grpc-allow-remote-host -grpc-insecure-mode"
        elif self._argvals["certificates_folder"]:
            launch_cmd += f' -grpc-allow-remote-host -grpc-certs-folder="{self._argvals["certificates_folder"]}"'

        logger.debug(f"Launching Fluent with command: {launch_cmd}")
        # Point at the caller's launch_fluent() line (warn -> helper -> _prepare -> __call__ -> launch_fluent -> caller).
        _warn_if_cwd_may_trigger_cmd_unc_fallback(
            self._argvals.get("cwd"), stacklevel=5
        )
        proc = subprocess.Popen(launch_cmd, **kwargs)
        slurm_job_id = _get_slurm_job_id(proc)
        logger.info(f"Slurm job id = {slurm_job_id}")
        self._argvals["slurm_job_id"] = slurm_job_id
        return slurm_job_id

    # The return hint names session classes that are imported only under
    # TYPE_CHECKING, so a runtime checker cannot resolve them.
    @no_runtime_type_check
    def _launch(self, slurm_job_id) -> Meshing | PureMeshing | Solver | SolverIcing:
        _await_fluent_launch(
            self._server_info_file_name,
            self._argvals["start_timeout"],
            self._sifile_last_mtime,
        )
        session = self._new_session._create_from_server_info_file(
            server_info_file_name=self._server_info_file_name,
            file_transfer_service=None,
            cleanup_on_exit=self._argvals["cleanup_on_exit"],
            start_transcript=self._argvals["start_transcript"],
            inside_container=False,
            allow_remote_host=True,
            certificates_folder=self._argvals["certificates_folder"],
            insecure_mode=self._argvals["insecure_mode"],
        )
        return session

    # The return hint names session classes that are imported only under
    # TYPE_CHECKING, so a runtime checker cannot resolve them.
    @no_runtime_type_check
    def __call__(
        self,
    ) -> "SlurmFuture[Meshing | PureMeshing | Solver | SolverIcing | SolverAero]":
        slurm_job_id = self._prepare()
        return SlurmFuture(
            ThreadPoolExecutor(max_workers=1).submit(self._launch, slurm_job_id),
            slurm_job_id,
        )
