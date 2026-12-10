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

"""A package providing Fluent's Solver and Meshing capabilities in Python."""

# isort: off

# config must be initialized before logging setup.
from ansys.fluent.core.module_config import *

# Logging has to be imported before importing other PyFluent modules
from ansys.fluent.core.diagnostics.logger import *

# isort: on

from ansys.fluent.core.diagnostics.exceptions import *
from ansys.fluent.core.diagnostics.journaling import convert_journal
from ansys.fluent.core.diagnostics.search import *
from ansys.fluent.core.execution import using as using
from ansys.fluent.core.execution.launcher.launch_options import *
from ansys.fluent.core.execution.launcher.launcher import *
from ansys.fluent.core.execution.session import *
from ansys.fluent.core.execution.session.session import BaseSession
from ansys.fluent.core.fields.field_data import *
from ansys.fluent.core.meshing import *
from ansys.fluent.core.offline.parametric_study import *
from ansys.fluent.core.services.batch_ops import *
from ansys.fluent.core.services.streaming_services.events_streaming import *
from ansys.fluent.core.solver.case_snapshot import CaseSnapshot
from ansys.fluent.core.solver.flobject import ExposureLevel  # noqa: E402
from ansys.fluent.core.utils import *
from ansys.fluent.core.utils.fluent_version import *
from ansys.fluent.core.utils.setup_for_fluent import *

__version__ = "0.46.dev0"

_VERSION_INFO = None
"""
Global variable indicating the version info of the PyFluent package.
Build timestamp and commit hash are added to this variable during packaging.
"""

import importlib as _importlib  # noqa: E402
import os as _os  # noqa: E402
import sys as _sys  # noqa: E402
import warnings as _warnings  # noqa: E402

_THIS_DIRNAME = _os.path.dirname(__file__)
_README_FILE = _os.path.normpath(_os.path.join(_THIS_DIRNAME, "docs", "README.rst"))

if _os.path.exists(_README_FILE):
    with open(_README_FILE, encoding="utf8") as f:
        __doc__ = f.read()

from ansys.fluent.core import offline as _file_reader
from ansys.fluent.core.connectivity import fluent_connection as _fluent_connection
from ansys.fluent.core.diagnostics import exceptions as _exceptions
from ansys.fluent.core.diagnostics import journaling as _journaling
from ansys.fluent.core.diagnostics import logger as _logger
from ansys.fluent.core.diagnostics import search as _search
from ansys.fluent.core.execution import docker as docker
from ansys.fluent.core.execution import scheduler as scheduler
from ansys.fluent.core.execution.docker import docker_compose as _docker_compose
from ansys.fluent.core.execution.docker import utils as _docker_utils
from ansys.fluent.core.execution.scheduler import machine_list as _machine_list
from ansys.fluent.core.execution.session import file as _session_file
from ansys.fluent.core.offline import parametric_study as _local_parametric_study

_sys.modules["ansys.fluent.core.docker"] = docker
_sys.modules["ansys.fluent.core.docker.docker_compose"] = _docker_compose
_sys.modules["ansys.fluent.core.docker.utils"] = _docker_utils
_sys.modules["ansys.fluent.core.scheduler"] = scheduler
_sys.modules["ansys.fluent.core.scheduler.load_machines"] = _importlib.import_module(
    "ansys.fluent.core.execution.scheduler.load_machines"
)
_sys.modules["ansys.fluent.core.scheduler.machine_list"] = _machine_list

_sys.modules["ansys.fluent.core.file_session"] = _session_file
_sys.modules["ansys.fluent.core.fluent_connection"] = _fluent_connection
_sys.modules["ansys.fluent.core.parametric"] = _local_parametric_study
_sys.modules["ansys.fluent.core.pyfluent_warnings"] = _exceptions
_sys.modules["ansys.fluent.core.filereader"] = _file_reader

_sys.modules["ansys.fluent.core.logger"] = _logger
_sys.modules["ansys.fluent.core.journaling"] = _journaling
_sys.modules["ansys.fluent.core.exceptions"] = _exceptions
_sys.modules["ansys.fluent.core.search"] = _search


class Fluent(BaseSession):
    """Fluent session management.

    This class serves as the primary base class for both meshing and solver
    sessions within PyFluent. It extends the core functionality
    provided by the base session instance.

    Attributes
    ----------
    Inherits all attributes from :class:`~ansys.fluent.core.execution.session.session.BaseSession`.
    """


def version_info() -> str:
    """Method returning the version of PyFluent being used.

    Returns
    -------
    str
        The PyFluent version being used.

    Notes
    -------
    Only available in packaged versions. Otherwise it will return __version__.
    """
    return _VERSION_INFO if _VERSION_INFO is not None else __version__


import pydoc as _pydoc  # noqa: E402

from ansys.fluent.core.utils import fldoc as _fldoc  # noqa: E402

_pydoc.text.docother = _fldoc.docother.__get__(_pydoc.text, _pydoc.TextDoc)


_config_by_deprecated_name = {
    "FLUENT_RELEASE_VERSION": "fluent_release_version",
    "FLUENT_DEV_VERSION": "fluent_dev_version",
    "EXAMPLES_PATH": "examples_path",
    "CONTAINER_MOUNT_SOURCE": "container_mount_source",
    "CONTAINER_MOUNT_TARGET": "container_mount_target",
    "INFER_REMOTING_IP": "infer_remoting_ip",
    "INFER_REMOTING_IP_TIMEOUT_PER_IP": "infer_remoting_ip_timeout_per_ip",
    "DATAMODEL_USE_STATE_CACHE": "datamodel_use_state_cache",
    "DATAMODEL_USE_ATTR_CACHE": "datamodel_use_attr_cache",
    "DATAMODEL_USE_NOCOMMANDS_DIFF_STATE": "datamodel_use_nocommands_diff_state",
    "DATAMODEL_RETURN_STATE_CHANGES": "datamodel_return_state_changes",
    "USE_FILE_TRANSFER_SERVICE": "use_file_transfer_service",
    "CODEGEN_OUTDIR": "codegen_outdir",
    "FLUENT_SHOW_MESH_AFTER_CASE_READ": "fluent_show_mesh_after_case_read",
    "FLUENT_AUTOMATIC_TRANSCRIPT": "fluent_automatic_transcript",
    "SUPPORT_SOLVER_INTERRUPT": "support_solver_interrupt",
    "START_WATCHDOG": "start_watchdog",
    "CHECK_HEALTH_TIMEOUT": "check_health_timeout",
    "CHECK_HEALTH": "check_health",
    "PRINT_SEARCH_RESULTS": "print_search_results",
    "CLEAR_FLUENT_PARA_ENVS": "clear_fluent_para_envs",
    "LAUNCH_FLUENT_STDOUT": "launch_fluent_stdout",
    "LAUNCH_FLUENT_STDERR": "launch_fluent_stderr",
    "LAUNCH_FLUENT_IP": "launch_fluent_ip",
    "LAUNCH_FLUENT_PORT": "launch_fluent_port",
    "LAUNCH_FLUENT_SKIP_PASSWORD_CHECK": "launch_fluent_skip_password_check",  # nosec B105: Not a password
}

from typing import TYPE_CHECKING as _TYPE_CHECKING  # noqa: E402

if not _TYPE_CHECKING:

    def __getattr__(name: str) -> str:
        """Get the value of a deprecated configuration variable."""
        if name in _config_by_deprecated_name:
            config_name = _config_by_deprecated_name[name]
            _warnings.warn(
                f"'{name}' is deprecated, use 'config.{config_name}' instead.",
                category=PyFluentDeprecationWarning,
            )
            return getattr(config, config_name)
        raise AttributeError(f"module '{__name__}' has no attribute '{name}'")
