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

"""Provides a module for launching Fluent in pim mode.

Examples
--------

>>> from ansys.fluent.core.execution.launcher.launcher import create_launcher
>>> from ansys.fluent.core.execution.launcher.launch_options import LaunchMode, FluentMode

>>> pim_meshing_launcher = create_launcher(LaunchMode.PIM, mode=FluentMode.MESHING)
>>> pim_meshing_session = pim_meshing_launcher()

>>> pim_solver_launcher = create_launcher(LaunchMode.PIM)
>>> pim_solver_session = pim_solver_launcher()
"""

# The session-class imports below exist only for type checking.
# pyright: reportImportCycles=false

from collections.abc import Mapping
import logging
import os
import tempfile
import time
from typing import TYPE_CHECKING, TypedDict

import grpc
from typing_extensions import Unpack

from ansys.fluent.core._type_checking import no_runtime_type_check
from ansys.fluent.core._types import LauncherArgsBase
from ansys.fluent.core.connectivity.file_transfer_service import (
    FileTransferStrategy,
    PimFileTransferService,
)
from ansys.fluent.core.connectivity.fluent_connection import (
    FluentConnection,
    _get_max_c_int_limit,
)
from ansys.fluent.core.execution.launcher.launch_options import (
    Dimension,
    FluentMode,
    _get_argvals_and_session,
)
from ansys.fluent.core.utils.fluent_version import FluentVersion
import ansys.platform.instancemanagement as pypim

if TYPE_CHECKING:
    from ansys.fluent.core.meshing.session.meshing import Meshing
    from ansys.fluent.core.meshing.session.pure_meshing import PureMeshing
    from ansys.fluent.core.solver.session.solver import Solver
    from ansys.fluent.core.solver.session.solver_aero import SolverAero
    from ansys.fluent.core.solver.session.solver_icing import SolverIcing


class PIMArgsWithoutMode(
    LauncherArgsBase, TypedDict, total=False
):  # pylint: disable=missing-class-docstring
    pass


class PIMArgs(
    PIMArgsWithoutMode, total=False
):  # pylint: disable=missing-class-docstring
    mode: FluentMode | str | None
    """Specifies the launch mode of Fluent for targeting a specific session type."""


_THIS_DIR = os.path.dirname(__file__)
_OPTIONS_FILE = os.path.join(_THIS_DIR, "fluent_launcher_options.json")
logger: logging.Logger = logging.getLogger("pyfluent.launcher")


class PIMLauncher:
    """Instantiates Fluent session in `PIM <https://pypim.docs.pyansys.com/version/stable/>`_ mode."""

    # Declared here, not in __init__, because the session classes are type-only imports.
    argvals: PIMArgs
    new_session: "type[Meshing | PureMeshing | Solver | SolverIcing | SolverAero]"
    file_transfer_service: FileTransferStrategy | None

    def __init__(
        self,
        **kwargs: Unpack[PIMArgs],
    ):
        """
        Launch a Fluent session in `PIM <https://pypim.docs.pyansys.com/version/stable/>`_ mode.

        Parameters
        ----------
        mode : FluentMode
            Specifies the launch mode of Fluent for targeting a specific session type.
        ui_mode : UIMode or str, optional
            Defines the user interface mode for Fluent. Accepts either a :class:`~ansys.fluent.core.execution.launcher.launch_options.UIMode` value
            or a corresponding string such as ``"no_gui"``, ``"hidden_gui"``, or ``"gui"``.
        graphics_driver : FluentWindowsGraphicsDriver or FluentLinuxGraphicsDriver
            Specifies the graphics driver for Fluent. Options are from the :class:`~ansys.fluent.core.execution.launcher.launch_options.FluentWindowsGraphicsDriver` enum
            (for Windows) or the :class:`~ansys.fluent.core.execution.launcher.launch_options.FluentLinuxGraphicsDriver` enum (for Linux).
        product_version : FluentVersion or str or float or int, optional
            Indicates the version of Ansys Fluent to launch. For example, to use version 2025 R1, pass
            any of ``FluentVersion.v251``, ``"25.1.0"``, ``"25.1"``, ``25.1``, or ``251``. Defaults to ``None``,
            which uses the newest installed version.
        dimension : Dimension or int, optional
            Specifies the geometric dimensionality of the Fluent simulation. Defaults to ``None``,
            which corresponds to ``Dimension.THREE``. Acceptable values include ``Dimension.TWO``,
            ``Dimension.THREE``, or integers ``2`` and ``3``.
        precision : Precision or str, optional
            Defines the floating point precision. Defaults to ``None``, which corresponds to
            ``Precision.DOUBLE``. Acceptable values include ``Precision.SINGLE``,
            ``Precision.DOUBLE``, or strings ``"single"`` and ``"double"``.
        processor_count : int, optional
            Specifies the number of processors to use. Defaults to ``None``, which uses 1 processor.
            In job scheduler environments, this value limits the total number of allocated cores.
        start_timeout : int, optional
            Maximum allowable time in seconds for connecting to the Fluent server. Defaults to 60 seconds.
        additional_arguments : str, optional
            Additional command-line arguments for Fluent, formatted as they would be on the command line.
        cleanup_on_exit : bool
            Determines whether to shut down the connected Fluent session upon exit or when calling
            the session's `exit()` method. Defaults to True.
        start_transcript : bool
            Indicates whether to start streaming the Fluent transcript in the client. Defaults to True;
            streaming can be controlled via `transcript.start()` and `transcript.stop()` methods on the session object.
        gpu : bool, optional
            If True, starts Fluent with GPU Solver enabled.
        start_watchdog : bool, optional
            If True and `cleanup_on_exit` is True, an independent watchdog process is run to ensure that any local
            GUI-less Fluent sessions started by PyFluent are properly closed when the current Python process ends.
        file_transfer_service : FileTransferStrategy, optional
            Service for uploading/downloading files to/from the server.

        Raises
        ------
        UnexpectedKeywordArgument
            If an unexpected keyword argument is provided.

        Notes
        -----
        In job scheduler environments (e.g., SLURM, LSF, PBS), resources and compute nodes are allocated,
        and core counts are queried from these environments before being passed to Fluent.
        """
        additional_arguments = kwargs.get("additional_arguments", "")
        start_watchdog = kwargs.get("start_watchdog")
        file_transfer_service = kwargs.get("file_transfer_service")

        if additional_arguments:
            logger.warning(
                "'additional_arguments' option for 'launch_fluent()' method is not supported "
                "when starting a remote Fluent PyPIM client."
            )

        if start_watchdog:
            logger.warning(
                "'start_watchdog' argument for 'launch_fluent()' method is not supported "
                "when starting a remote Fluent PyPIM client."
            )
        self.argvals, self.new_session = _get_argvals_and_session(kwargs)
        self.file_transfer_service = file_transfer_service
        if self.argvals.get("start_timeout") is None:
            self.argvals["start_timeout"] = 60

    def __call__(self) -> "Meshing | PureMeshing | Solver | SolverIcing | SolverAero":
        logger.info("Starting Fluent remotely. The startup configuration is ignored.")
        if self.argvals["product_version"]:
            fluent_product_version = str(
                FluentVersion(self.argvals["product_version"]).number
            )
        else:
            fluent_product_version = str(
                FluentVersion(FluentVersion.current_release()).number
            )

        return launch_remote_fluent(
            session_cls=self.new_session,
            start_transcript=self.argvals["start_transcript"],
            product_version=fluent_product_version,
            cleanup_on_exit=self.argvals["cleanup_on_exit"],
            mode=self.argvals["mode"],
            dimensionality=self.argvals["dimension"],
            launcher_args=self.argvals,
            file_transfer_service=self.file_transfer_service,
        )


def get_ip_port_password(
    file_service: PimFileTransferService,
    filename: str = "sifile.txt",
    max_retries: int = 20,
    wait_time_between_retries: float = 1,  # seconds
) -> tuple[str, str] | tuple[str, int, str]:
    """
    Downloads the file with retries and parses server info.

    Parameters
    ----------
    file_service: PimFileTransferService
        Service object with method download_file(filename, target_dir).
    filename: str
        Name of the file to download.
    max_retries: int
        Maximum number of attempts.
    wait_time_between_retries: float
        Seconds to wait between retries (can be fractional, e.g., 0.5 for half a second).

    Returns
    -------
    tuple[str, int, str] | tuple[str, str]
        ``(ip, port, password)``, or ``(unix_socket, password)`` for a Unix socket address.

    Raises
    ------
    TimeoutError
        If unable to download the server info file after multiple retries.
    """
    with tempfile.TemporaryDirectory(prefix="fluent_sifile_") as tmpdir:
        for attempt in range(1, max_retries + 1):
            try:
                file_service.download_file(filename, tmpdir)
                break
            except Exception as ex:
                logger.warning(
                    f"Attempt {attempt} of {max_retries} failed to download {filename}: {ex}"
                )
                if attempt == max_retries:
                    raise TimeoutError(
                        f"Failed to download file '{filename}' after {max_retries} attempts "
                        f"with {wait_time_between_retries}s between retries."
                    ) from ex
                time.sleep(wait_time_between_retries)

        from ansys.fluent.core.execution.session.session import (
            _parse_server_info_file,
        )

        return _parse_server_info_file(os.path.join(tmpdir, filename))


@no_runtime_type_check
def launch_remote_fluent(
    session_cls: "type[Meshing | PureMeshing | Solver | SolverIcing | SolverAero]",
    start_transcript: bool,
    product_version: str | None = None,
    cleanup_on_exit: bool = True,
    mode: FluentMode = FluentMode.SOLVER,
    dimensionality: Dimension | int = Dimension.THREE,
    launcher_args: Mapping[str, object] | None = None,
    file_transfer_service: FileTransferStrategy | None = None,
) -> "Meshing | PureMeshing | Solver | SolverIcing | SolverAero":
    """Launch Fluent remotely using `PyPIM <https://pypim.docs.pyansys.com>`.

    Ensure that you are in an environment where PyPIM is configured.
    Use the :func:`pypim.is_configured <ansys.platform.instancemanagement.is_configured>`
    method to verify that PyPIM is configured.

    Parameters
    ----------
    session_cls: type(Meshing) | type(PureMeshing) | type(Solver) | type(SolverIcing) | type(SolverAero)
        Session type.
    start_transcript: bool
        Whether to start streaming the Fluent transcript in the client.
    product_version : str, optional
        Version of Ansys Fluent to launch. Default is ``None`` for the newest version.
    cleanup_on_exit : bool, optional
        Whether to clean up and exit Fluent when Python exits. Default is ``True``.
    mode : FluentMode, optional
        Launch Fluent in meshing mode. Default is ``FluentMode.SOLVER``.
    dimensionality : Dimension | int
        Geometric dimensionality of the Fluent simulation. Default is Dimension.THREE.
    file_transfer_service : FileTransferStrategy, optional
        Service for uploading/downloading files to/from the server.
    launcher_args : Mapping[str, object], optional
        Launcher arguments.

    Returns
    -------
    Meshing | PureMeshing | Solver | SolverIcing | SolverAero
        Session object.

    Raises
    ------
    TimeoutError
        If unable to download the server info file after multiple retries.
    """

    pim = pypim.connect()

    instance = create_fluent_instance(
        pim=pim,
        mode=mode,
        dimensionality=Dimension(dimensionality),
        product_version=product_version,
    )

    instance.wait_for_ready()

    ip, port, password = get_ip_port_password(
        file_service=PimFileTransferService(pim_instance=instance)
    )

    channel = instance.build_grpc_channel(
        options=[
            ("grpc.max_send_message_length", _get_max_c_int_limit()),
            ("grpc.max_receive_message_length", _get_max_c_int_limit()),
        ],
    )

    fluent_connection = create_fluent_connection(
        ip=ip,
        port=port,
        password=password,
        channel=channel,
        cleanup_on_exit=cleanup_on_exit,
        instance=instance,
        launcher_args=launcher_args,
    )

    file_transfer_service = get_file_transfer_service(
        file_transfer_service, fluent_connection
    )

    return session_cls(
        fluent_connection=fluent_connection,
        scheme_eval=fluent_connection.scheme_eval,
        file_transfer_service=file_transfer_service,
        start_transcript=start_transcript,
    )


def create_fluent_instance(
    pim: pypim.Client,
    mode: FluentMode,
    dimensionality: Dimension,
    product_version: str | None,
) -> pypim.Instance:
    """Create a Fluent instance based on mode and dimensionality."""

    product_name = (
        "fluent-meshing"
        if FluentMode.is_meshing(mode)
        else "fluent-2ddp" if dimensionality == Dimension.TWO else "fluent-3ddp"
    )

    return pim.create_instance(
        product_name=product_name, product_version=product_version
    )


def create_fluent_connection(
    ip: str,
    port: int,
    password: str,
    channel: grpc.Channel,
    cleanup_on_exit: bool,
    instance: pypim.Instance,
    launcher_args: Mapping[str, object] | None,
) -> FluentConnection:
    """Create a Fluent connection.

    Raises
    ------
    TypeError
        If ``launcher_args["slurm_job_id"]`` is neither a string nor ``None``.
    """

    slurm_job_id = launcher_args.get("slurm_job_id") if launcher_args else None
    if slurm_job_id is not None and not isinstance(slurm_job_id, str):
        raise TypeError("launcher_args['slurm_job_id'] must be a str or None")

    return FluentConnection(
        ip=ip,
        port=port,
        password=password,
        channel=channel,
        cleanup_on_exit=cleanup_on_exit,
        remote_instance=instance,
        slurm_job_id=slurm_job_id,
    )


def get_file_transfer_service(
    file_transfer_service: FileTransferStrategy | None,
    fluent_connection: FluentConnection,
) -> FileTransferStrategy:
    """Get the file transfer service."""

    return (
        file_transfer_service
        if file_transfer_service
        else PimFileTransferService(pim_instance=fluent_connection._remote_instance)
    )
