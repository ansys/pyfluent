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

"""Provides a module for launching utilities."""

from collections.abc import Mapping
import logging
import ntpath
import os
from pathlib import Path
import platform
import shutil
import socket
import subprocess
import sys
import time
from typing import Any
import warnings

from ansys.fluent.core.diagnostics.exceptions import (
    InvalidArgument,
    PyFluentDeprecationWarning,
)
from ansys.fluent.core.execution.launcher.error_warning_messages import (
    LIGHTWEIGHT_MODE_IGNORED_WITH_CASE_DATA,
    LIGHTWEIGHT_MODE_IGNORED_WITH_JOURNAL,
)
from ansys.fluent.core.utils.networking import find_remoting_ip

logger: logging.Logger = logging.getLogger("pyfluent.launcher")


class ComposeConfig:
    """Configuration for Docker or Podman Compose usage in PyFluent.

    A flag set to ``None`` falls back to its corresponding environment setting.
    Passing anything other than a ``bool`` or ``None`` for either flag raises
    :class:`TypeError`.
    """

    def __init__(
        self,
        use_docker_compose: bool | None = None,
        use_podman_compose: bool | None = None,
    ):
        flags: dict[str, object] = {
            "use_docker_compose": use_docker_compose,
            "use_podman_compose": use_podman_compose,
        }
        for name, value in flags.items():
            if value is not None and not isinstance(value, bool):
                raise TypeError(f"{name} must be a bool or None")

        from ansys.fluent.core.module_config import config

        self._env_docker = config.use_docker_compose
        self._env_podman = config.use_podman_compose

        self._use_docker = use_docker_compose
        self._use_podman = use_podman_compose

        if use_docker_compose is None and self._env_docker:
            self._warn_env_deprecated()
        if use_podman_compose is None and self._env_podman:
            self._warn_env_deprecated()

    def _warn_env_deprecated(self):
        warnings.warn(
            (
                "The environment variables 'PYFLUENT_USE_DOCKER_COMPOSE' and "
                "'PYFLUENT_USE_PODMAN_COMPOSE' are deprecated. "
                "Use the 'use_docker_compose' and 'use_podman_compose' parameters instead."
            ),
            category=PyFluentDeprecationWarning,
            stacklevel=3,
        )

    @property
    def use_docker_compose(self) -> bool:
        """Check if Docker Compose is configured to be used."""
        return self._use_docker if self._use_docker is not None else self._env_docker

    @property
    def use_podman_compose(self) -> bool:
        """Check if Podman Compose is configured to be used."""
        return self._use_podman if self._use_podman is not None else self._env_podman

    @property
    def is_compose(self) -> bool:
        """Check if either Docker Compose or Podman Compose is configured to be used."""
        return self.use_docker_compose or self.use_podman_compose


def is_windows() -> bool:
    """Check if the current operating system is Windows."""
    return platform.system() == "Windows"


def _cwd_may_trigger_cmd_unc_fallback(path: str | Path) -> bool:
    r"""Check whether a Windows path looks like a UNC (Universal Naming Convention) path.

    A UNC path addresses a network resource and begins with two leading
    separators followed by a host name, for example ``\\server\share\dir``.
    Both backslash and forward-slash separators are accepted, and the
    extended-length UNC prefix ``\\?\UNC\server\share`` is recognized.

    Parameters
    ----------
    path : str | Path
        The Windows path to inspect. Forward slashes are treated as
        equivalent to backslashes.

    Returns
    -------
    bool
        ``True`` if ``path`` looks like a UNC path, ``False`` otherwise.

    Notes
    -----
    This is a purely syntactic check. The following edge cases are not
    handled:

    - Existence or reachability of the host/share is not verified.
    - The presence of a share component is not required; a path with only a
      host (for example ``\\server``) is reported as UNC.
    - Win32 device-namespace paths (``\\?\C:\...`` and ``\\.\device``) are
      reported as non-UNC, with the sole exception of the ``\\?\UNC\``
      extended UNC prefix.
    - The check is Windows-oriented; a POSIX path with two leading slashes
      (for example ``//mnt/data``) is reported as UNC even though it is not a
      network path on that platform.
    - Environment variables and ``~`` are not expanded before the check.
    """
    # ntpath.splitdrive returns the \\server\share (or device namespace)
    # component as the drive, defining what a UNC drive is.
    drive = ntpath.splitdrive(os.fspath(path))[0].replace("/", "\\")
    if drive.upper().startswith("\\\\?\\"):
        return drive.upper().startswith("\\\\?\\UNC\\")
    return drive.startswith("\\\\") and not drive.startswith("\\\\.\\")


def _warn_if_cwd_may_trigger_cmd_unc_fallback(
    cwd: str | Path | None, stacklevel: int = 4
) -> None:
    r"""Warn when the effective Windows working directory looks like a UNC path.

    Fluent inherits the process working directory when ``cwd`` is not set. A relative
    ``cwd`` is resolved to an absolute path first, so a UNC share is detected even when
    the Python process itself runs from one.

    Parameters
    ----------
    cwd : str | Path | None
        The requested working directory, or ``None`` to use the process directory.
    stacklevel : int, optional
        Stack level forwarded to :func:`warnings.warn` so the warning points at the
        user's ``launch_fluent()`` call (warn -> helper -> __call__ -> launch_fluent
        -> caller). Defaults to ``4``.
    """
    try:
        effective_cwd = os.path.abspath(cwd) if cwd else os.getcwd()
    except FileNotFoundError:
        # The current directory was deleted; skip the advisory warning.
        return
    if is_windows() and _cwd_may_trigger_cmd_unc_fallback(effective_cwd):
        warnings.warn(
            "On Windows, the working directory looks like a UNC path (for "
            r"example '\\server\share'), which Fluent cannot use. Pass a "
            "local directory as 'cwd'. See the 'Working directory' section "
            "of the PyFluent launch guide for details: "
            "https://fluent.docs.pyansys.com/version/stable/user_guide/"
            "session/launching_ansys_fluent.html#working-directory",
            UserWarning,
            stacklevel=stacklevel,
        )


def _get_subprocess_kwargs_for_fluent(
    env: Mapping[str, object], argvals
) -> dict[str, Any]:
    import ansys.fluent.core as pyfluent

    scheduler_options = argvals.get("scheduler_options")
    is_slurm = scheduler_options and scheduler_options["scheduler"] == "slurm"
    kwargs: dict[str, Any] = {}
    if is_slurm:
        kwargs.update(stdout=subprocess.PIPE)
    else:
        kwargs.update(
            stdout=pyfluent.config.launch_fluent_stdout,
            stderr=pyfluent.config.launch_fluent_stderr,
        )
    if is_windows():
        kwargs.update(
            shell=True,
            creationflags=subprocess.CREATE_NEW_PROCESS_GROUP
            | subprocess.CREATE_NO_WINDOW,
        )
    else:
        kwargs.update(shell=True, start_new_session=True)
    fluent_env = os.environ.copy()
    if env:
        fluent_env.update({k: str(v) for k, v in env.items()})
    fluent_env["REMOTING_THROW_LAST_TUI_ERROR"] = "1"
    fluent_env["REMOTING_THROW_LAST_SETTINGS_ERROR"] = "1"
    if pyfluent.config.clear_fluent_para_envs:
        fluent_env.pop("PARA_NPROCS", None)
        fluent_env.pop("PARA_MESH_NPROCS", None)

    if pyfluent.config.launch_fluent_ip:
        fluent_env["REMOTING_SERVER_ADDRESS"] = pyfluent.config.launch_fluent_ip

    if pyfluent.config.launch_fluent_port:
        fluent_env["REMOTING_PORTS"] = (
            f"{pyfluent.config.launch_fluent_port}/portspan=2"
        )

    if pyfluent.config.launch_fluent_skip_password_check:
        fluent_env["FLUENT_LAUNCHED_FROM_PYFLUENT"] = "1"

    if not is_slurm:
        if (
            pyfluent.config.infer_remoting_ip
            and "REMOTING_SERVER_ADDRESS" not in fluent_env
        ):
            remoting_ip = find_remoting_ip()
            if remoting_ip:
                fluent_env["REMOTING_SERVER_ADDRESS"] = remoting_ip

    if not pyfluent.config.fluent_automatic_transcript:
        fluent_env["FLUENT_NO_AUTOMATIC_TRANSCRIPT"] = "1"

    kwargs.update(env=fluent_env)
    return kwargs


def _get_app_data_root() -> Path:
    if sys.platform == "win32":
        return Path(os.environ.get("APPDATA", Path.home() / "AppData" / "Roaming"))
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Application Support"
    if sys.platform.startswith(("linux", "freebsd", "openbsd")):
        return Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local" / "share"))
    return Path.home() / ".config"


def _update_server_info_file(server_info_file_name: str, pid: int | None = None):
    try:
        servers_dir = _get_app_data_root() / "pyfluent" / "servers"
        servers_dir.mkdir(parents=True, exist_ok=True)
        si_file = servers_dir / Path(server_info_file_name).name
        shutil.copy2(server_info_file_name, si_file)
        if pid is not None:
            with open(si_file, "a", encoding="utf-8") as f:
                f.write(f"\n{pid}")
    except PermissionError:
        logger.warning("Insufficient permissions to update server info file. Skipping.")


def _await_fluent_launch(
    server_info_file_name: str,
    start_timeout: int,
    sifile_last_mtime: float,
    pid: int | None = None,
):
    """Wait for successful fluent launch or raise an error."""
    while True:
        if Path(server_info_file_name).stat().st_mtime > sifile_last_mtime:
            time.sleep(1)
            logger.info("Fluent has been successfully launched.")
            _update_server_info_file(server_info_file_name, pid)
            break
        if start_timeout == 0:
            raise TimeoutError("The launch process has timed out.")
        time.sleep(1)
        start_timeout -= 1
        logger.info("Waiting for Fluent to launch...")
        if start_timeout >= 0:
            logger.info(f"...{start_timeout} seconds remaining")


def _confirm_watchdog_start(start_watchdog, cleanup_on_exit, fluent_connection):
    """Confirm whether Fluent is running locally, and whether the Watchdog should be
    started."""
    if start_watchdog is None and cleanup_on_exit:
        host = fluent_connection.connection_properties.cortex_host
        if host == socket.gethostname():
            logger.debug(
                "Fluent running on the host machine and 'cleanup_on_exit' activated, will launch Watchdog."
            )
            start_watchdog = True
    return start_watchdog


def _build_journal_argument(
    topy: None | bool | str, journal_file_names: None | str | list[str]
) -> str:
    """Build Fluent commandline journal argument."""

    def _impl(
        topy: None | bool | str, journal_file_names: None | str | list[str]
    ) -> str:
        if journal_file_names and not isinstance(journal_file_names, (str, list)):
            raise TypeError(
                "Use 'journal_file_names' to specify and convert journal files."
            )
        if topy and not journal_file_names:
            raise InvalidArgument(
                "Use 'journal_file_names' to specify and convert journal files."
            )
        fluent_jou_arg = ""
        if isinstance(journal_file_names, str):
            journal_file_names = [journal_file_names]
        if journal_file_names:
            fluent_jou_arg += "".join(
                [f' -i "{journal}"' for journal in journal_file_names]
            )
        if topy:
            if isinstance(topy, str):
                fluent_jou_arg += f' -topy="{topy}"'
            else:
                fluent_jou_arg += " -topy"
        return fluent_jou_arg

    return _impl(topy, journal_file_names)


def _validate_lightweight_with_journal(
    lightweight_mode: bool | None, journal_file_names: None | str | list[str]
) -> tuple[bool, str | None]:
    """Validate that lightweight_mode and journal_file_names are not both provided.

    Parameters
    ----------
    lightweight_mode : bool | None
        Lightweight mode flag.
    journal_file_names : None | str | list[str]
        Journal file names.

    Returns
    -------
    tuple[bool, str | None]
        A tuple where:
        - First element (bool): True if lightweight_mode should be disabled, False otherwise.
        - Second element (str | None): Warning message if lightweight_mode should be disabled, None otherwise.
    """
    if lightweight_mode and journal_file_names:
        return (True, LIGHTWEIGHT_MODE_IGNORED_WITH_JOURNAL)
    return (False, None)


def _validate_lightweight_with_case_data(
    lightweight_mode: bool | None, case_data_file_name: None | str
) -> tuple[bool, str | None]:
    """Validate that lightweight_mode and case_data_file_name are not both provided.

    Parameters
    ----------
    lightweight_mode : bool | None
        Lightweight mode flag.
    case_data_file_name : None | str
        Case-data file name.

    Returns
    -------
    tuple[bool, str | None]
        A tuple where:
        - First element (bool): True if lightweight_mode should be disabled, False otherwise.
        - Second element (str | None): Warning message if lightweight_mode should be disabled, None otherwise.
    """
    if lightweight_mode and case_data_file_name:
        return (True, LIGHTWEIGHT_MODE_IGNORED_WITH_CASE_DATA)
    return (False, None)


def _build_case_data_arguments(
    case_file_name: None | str,
    case_data_file_name: None | str,
    cwd: str | os.PathLike[str] | None = None,
) -> str:
    """Build Fluent commandline case and data file arguments.

    Parameters
    ----------
    case_file_name : None | str
        Path to the case file.
    case_data_file_name : None | str
        Path to the case file to read with its co-located, same-name data file.
        Mutually exclusive with ``case_file_name``.
    cwd : str | os.PathLike[str] | None
        Working directory used to resolve relative file paths.

    Returns
    -------
    str
        Fluent's case/data arguments string.

    Raises
    ------
    InvalidArgument
        If both file arguments are provided, a required file cannot be found,
        or the matching data file name cannot be determined.

    """
    if case_file_name and case_data_file_name:
        raise InvalidArgument(
            "case_file_name and case_data_file_name cannot both be provided. "
            "Use case_file_name to read only a case file. To read both case and "
            "data, use case_data_file_name with the case file path; the data file "
            "must be in the same directory and share the same file name, "
            "except for the .dat extension instead of .cas."
        )
    file_name = case_file_name or case_data_file_name
    if not file_name:
        return ""
    case_path = Path(file_name)
    if cwd and not case_path.is_absolute():
        case_path = Path(cwd) / case_path
    if not case_path.is_file():
        raise InvalidArgument(f"Case file '{case_path}' does not exist.")
    if case_file_name:
        return f' -case "{str(file_name)}"'

    matching_data_name = None
    for case_suffix, data_suffix in (
        (".cas.h5", ".dat.h5"),
        (".cas.gz", ".dat.gz"),
        (".cas", ".dat"),
    ):
        if case_path.name.lower().endswith(case_suffix):
            matching_data_name = case_path.name[: -len(case_suffix)] + data_suffix
            break
    if matching_data_name is None:
        raise InvalidArgument(
            f"Cannot determine the matching data file for case '{file_name}'. "
            "case_data_file_name must specify a .cas, .cas.h5, or .cas.gz case file "
            "with a co-located, same-name data file."
        )
    data_path = case_path.with_name(matching_data_name)
    if not data_path.is_file():
        raise InvalidArgument(f"Data file '{data_path}' does not exist.")
    return f' -case "{str(file_name)}" -data'
