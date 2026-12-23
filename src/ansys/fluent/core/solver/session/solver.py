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

"""Full Fluent solver session (:class:`Solver`).

Inheritance
-----------
::

    BaseSession (private)
    └── Solver          ← this class
        ├── SolverAero
        ├── SolverIcing
        └── SolverLite
"""

from collections.abc import Mapping
import logging
import threading
from typing import TYPE_CHECKING, Any, cast
import warnings
import weakref

import ansys.fluent.core as pyfluent
from ansys.fluent.core._tools.settings.state_types import DictStateType
from ansys.fluent.core._type_checking import no_runtime_type_check
from ansys.fluent.core.connectivity.file_transfer_service import FileTransferStrategy
from ansys.fluent.core.connectivity.fluent_connection import FluentConnection
from ansys.fluent.core.diagnostics.exceptions import (
    DeprecatedSettingWarning,
    PyFluentDeprecationWarning,
)
from ansys.fluent.core.execution.session._shared import (
    _make_datamodel_module,
    _make_tui_module,
)
from ansys.fluent.core.execution.session.session import BaseSession
from ansys.fluent.core.fields.field_data.live_field_data import ZoneInfo, ZoneType
from ansys.fluent.core.fields.reduction import Reduction
from ansys.fluent.core.module_config import config
from ansys.fluent.core.services.scheme_interpreter import SchemeInterpreter
from ansys.fluent.core.services.streaming_services.events_streaming import SolverEvent
from ansys.fluent.core.services.streaming_services.monitor_streaming import (
    MonitorsManager,
)
from ansys.fluent.core.solver import flobject
from ansys.fluent.core.solver.flobject import (
    Group,
    NamedObject,
    SettingsBase,
    StateT,
    StateType,
)
from ansys.fluent.core.solver.session.http_solver import HttpSolver
from ansys.fluent.core.system_coupling import SystemCoupling
from ansys.fluent.core.utils.fluent_version import (
    get_version_for_file_name,
)
from ansys.fluent.core.workflow_old import ClassicWorkflow

if TYPE_CHECKING:
    from ansys.fluent.core.generated.v261.object_model.preferences import (
        Root as preferences_root,
    )
    import ansys.fluent.core.generated.v261.solver.settings as settings_root
    from ansys.fluent.core.generated.v261.solver.tui import main_menu
    from ansys.fluent.core.meshing.session.meshing import Meshing


tui_logger: logging.Logger = logging.getLogger("pyfluent.tui")
datamodel_logger: logging.Logger = logging.getLogger("pyfluent.datamodel")


def _set_state_safe(obj: SettingsBase, state: StateType):
    try:
        obj.set_state(state)
    except RuntimeError:
        if isinstance(obj, NamedObject):
            for k, v in state.items():
                _set_state_safe(obj[k], v)
        elif isinstance(obj, Group):
            for k, v in state.items():
                _set_state_safe(getattr(obj, k), v)
        else:
            datamodel_logger.debug(f"set_state failed at {obj.path}")


class Solver(BaseSession, settings_root.root if TYPE_CHECKING else object):
    """Fluent solver session.

    Provides access to Fluent's full solver capabilities: settings tree,
    TUI commands, solution monitors, field data, workflows, and more.

    Attributes
    ----------
    settings : settings_root
        Root of the solver settings tree.  Use for all case/solver
        configuration, e.g.
        ``session.settings.setup.models.energy.enabled.set_state(True)``.
    tui : main_menu
        Root of the Fluent solver TUI.  Access commands as Python
        attributes, e.g. ``session.tui.solve.iterate(10)``.
    workflow : ClassicWorkflow
        Classic Fluent workflow object.
    preferences : preferences_root
        Root of the ``preferences`` datamodel.
    fields : Fields
        Field data container (``solution_variable_info``,
        ``solution_variable_data``, ``reduction``, ``field_data``).
    monitors : MonitorsManager
        Residual and report-definition monitors; auto-refreshed on
        solution events. See the :ref:`monitors API <ref_ansys_fluent_core_services_monitors>` for details.
    system_coupling : SystemCoupling
        System Coupling co-simulation integration object.
    scheme : SchemeInterpreter
        Direct access to Fluent's Scheme interpreter. See the :ref:`scheme interpreter API <ref_ansys_fluent_core_services_scheme_interpreter>` for details.
    application_runtime : ApplicationRuntime
        Fluent application runtime. See :attr:`~ansys.fluent.core.execution.session.session.BaseSession.application_runtime` for details.
    journal : Journal
        Fluent journal recorder; call :meth:`~Journal.start` /
        :meth:`~Journal.stop`.
    transcript : TranscriptStreaming
        Fluent console transcript; call ``.start()`` / ``.stop()``.
    events : EventsManager
        Subscribe to solver events (``SolverEvent``). See the :ref:`events API <ref_ansys_fluent_core_services_events>` for details.
    """

    def __init__(
        self,
        fluent_connection: "FluentConnection",
        scheme_eval: SchemeInterpreter,
        file_transfer_service: "FileTransferStrategy | None" = None,
        start_transcript: bool = True,
        launcher_args: Mapping[str, object] | None = None,
    ) -> None:
        """Solver session.

        Parameters
        ----------
        fluent_connection : FluentConnection
            Encapsulates a :class:`~ansys.fluent.core.connectivity.fluent_connection.FluentConnection`.
        scheme_eval: SchemeInterpreter
            Instance of :class:`~ansys.fluent.core.services.scheme_interpreter.SchemeInterpreter` to execute Fluent's scheme code on.
        file_transfer_service : Optional
            Service for uploading and downloading files.
        start_transcript : bool, optional
            Whether to start the Fluent transcript in the client.
            The default is ``True``, in which case the Fluent
            transcript can be subsequently started and stopped
            using method calls on the ``Session`` object.
        """
        super().__init__(
            fluent_connection=fluent_connection,
            scheme_eval=scheme_eval,
            file_transfer_service=file_transfer_service,
            start_transcript=start_transcript,
            launcher_args=launcher_args,
            event_type=SolverEvent,
            get_zones_info=weakref.WeakMethod(self._get_zones_info),
        )
        self._settings = None
        self._build_from_fluent_connection(
            fluent_connection, scheme_eval, launcher_args=launcher_args
        )

    @classmethod
    def from_http(
        cls,
        url: str,
        token: str,
    ) -> "HttpSolver":
        """Create a solver session connected via REST (HTTP) transport.

        Returns an :class:`~ansys.fluent.core.solver.session.http_solver.HttpSolver`
        instance - a standalone REST-backed session that is independent of the
        gRPC infrastructure.

        Parameters
        ----------
        url : str
            REST server URL (e.g., ``"http://127.0.0.1:5000"``).
        token : str
            Authentication token for the REST server.

        Returns
        -------
        HttpSolver
            A new solver session connected via REST transport.

        Examples
        --------
        >>> solver = Solver.from_http(
        ...     url="http://127.0.0.1:5000",
        ...     token="my-token"
        ... )
        >>> solver.settings.setup.models.energy.enabled()
        """
        from ansys.fluent.core.rest.client import FluentRestClient

        rest_client = FluentRestClient.connect(
            url=url,
            token=token,
        )
        return HttpSolver(rest_client)

    def _build_from_fluent_connection(
        self,
        fluent_connection: "FluentConnection",
        scheme_eval: SchemeInterpreter,
        file_transfer_service: "FileTransferStrategy | None" = None,
        launcher_args: Mapping[str, object] | None = None,
    ):
        self._tui_service = self._datamodel_service_tui
        self._se_service = self._datamodel_service_se
        self._tui = None
        self._workflow = None
        self._system_coupling = None
        self._fluent_version = None
        self._bg_session_threads = []
        self._launcher_args = launcher_args
        self.fields.reduction = fluent_connection._service_factory.reduction
        self.fields.reduction.set_context(self)
        self.fields.solution_variable_info = (
            fluent_connection._service_factory.solution_variable_info
        )
        self.fields.solution_variable_data = (
            fluent_connection._service_factory.solution_variable_data
        )

        #: Manage Fluent's solution monitors.
        self.monitors: MonitorsManager = (
            fluent_connection._service_factory._get_monitors_manager(
                fluent_connection._id
            )
        )
        if not config.disable_monitor_refresh_on_init:
            self.events.register_callback(
                (SolverEvent.SOLUTION_INITIALIZED, SolverEvent.DATA_LOADED),
                self.monitors.refresh,
            )

        fluent_connection.register_finalizer_cb(self.monitors.stop)

        # Background sessions should be finalized before finalizing the
        # gRPC services of the main session.
        fluent_connection.register_finalizer_cb(
            weakref.WeakMethod(self._stop_bg_sessions), at_start=True
        )

    # The return hint names a generated, version-specific class imported only
    # under TYPE_CHECKING, so a runtime checker cannot resolve it.
    @property
    @no_runtime_type_check
    def settings(self) -> "settings_root.root":
        """Settings root handle.

        See the :ref:`settings root <ref_root>` for the complete solver
        settings hierarchy and available configuration objects.
        """
        if self._settings is None:
            #: Root settings object.
            self._settings = flobject.get_root(
                flproxy=self._settings_service,
                version=self._version,
                interrupt=Solver._interrupt,
                is_interruptible_command=Solver._is_interruptible_command,
                file_transfer_service=self._file_transfer_service,
                scheme_eval=self.scheme.eval,
            )
        return cast("settings_root.root", self._settings)

    def _get_zones_info(self) -> list[ZoneInfo]:
        return [
            ZoneInfo(
                _id=zone_info.zone_id,
                name=zone_info.name,
                zone_type=ZoneType.CELL if zone_info.is_cell_thread else ZoneType.FACE,
            )
            for zone_info in self.fields.solution_variable_info.get_zones_info()._zones_info.values()
        ]

    @property
    def reduction(self) -> Reduction:
        """``Reduction`` handle."""
        warnings.warn(
            "reduction is deprecated. Use fields.reduction instead.",
            PyFluentDeprecationWarning,
        )
        return self.fields.reduction

    @property
    def _version(self):
        """Fluent's product version."""
        if self._fluent_version is None:
            self._fluent_version = get_version_for_file_name(session=self)
        return self._fluent_version

    # The return hint names a generated, version-specific class imported only
    # under TYPE_CHECKING, so a runtime checker cannot resolve it.
    @property
    @no_runtime_type_check
    def tui(self) -> "main_menu":
        """Instance of ``main_menu`` on which Fluent's SolverTUI methods can be
        executed. See the :ref:`solver TUI <ref_solver_tui>` documentation for
        the complete hierarchy of menus, commands, and related TUI methods."""
        if self._tui is None:
            self._tui = _make_tui_module(self, "solver")

        return cast("main_menu", self._tui)

    @property
    def workflow(self) -> ClassicWorkflow:
        """Datamodel root for workflow.

        See the :ref:`solver workflow datamodel
        <ref_solver_datamodel_workflow>` for the complete hierarchy of workflow
        objects and operations.
        """
        if not self._workflow:
            self._workflow = ClassicWorkflow(
                _make_datamodel_module(self, "workflow"),
                Solver,
                self.get_fluent_version(),
            )
        return self._workflow

    @classmethod
    def _interrupt(cls, command):
        _interruptible_commands = [
            "solution/run-calculation/iterate",
            "solution/run-calculation/calculate",
            "solution/run-calculation/dual-time-iterate",
        ]
        if config.support_solver_interrupt:
            if command.path in _interruptible_commands:
                command._root.solution.run_calculation.interrupt()

    @classmethod
    def _is_interruptible_command(cls, command) -> bool:
        """Return True when *command* is a solver command that can be interrupted."""
        _interruptible_commands = [
            "solution/run-calculation/iterate",
            "solution/run-calculation/calculate",
            "solution/run-calculation/dual-time-iterate",
        ]
        return command.path in _interruptible_commands

    @property
    def system_coupling(self) -> SystemCoupling:
        """System coupling object."""
        if self._system_coupling is None:
            self._system_coupling = SystemCoupling(self)
        return self._system_coupling

    # The return hint names a generated, version-specific class imported only
    # under TYPE_CHECKING, so a runtime checker cannot resolve it.
    @property
    @no_runtime_type_check
    def preferences(self) -> "preferences_root":
        """Datamodel root of preferences.

        See the :ref:`solver preferences datamodel
        <ref_solver_datamodel_preferences>` for the complete hierarchy of
        preference objects and operations.
        """
        if self._preferences is None:
            self._preferences = _make_datamodel_module(self, "preferences")
        return cast("preferences_root", self._preferences)

    def _start_bg_session_and_sync(self, launcher_args: dict[str, object]) -> None:
        """Start a background session and sync it with the current session."""
        try:
            # launch_fluent validates this dynamic kwargs mapping at runtime;
            # its Unpack[TypedDict] overload cannot accept Mapping[str, object].
            bg_session = pyfluent.launch_fluent(**cast("dict[str, Any]", launcher_args))
        except Exception as ex:
            raise RuntimeError("Unable to read mesh") from ex
        state = self.settings.get_state()
        super()._build_from_fluent_connection(
            bg_session._fluent_connection,
            bg_session._fluent_connection.scheme_eval,
            event_type=SolverEvent,
            launcher_args=launcher_args,
        )
        self._build_from_fluent_connection(
            bg_session._fluent_connection,
            bg_session._fluent_connection.scheme_eval,
            launcher_args=launcher_args,
        )
        # TODO temporary fix till set_state at settings root is fixed
        _set_state_safe(self.settings, state)

    def _stop_bg_sessions(self):
        """Stop all background sessions."""
        for thread in self._bg_session_threads:
            if thread.is_alive():
                thread.join()

    def read_case_lightweight(self, file_name: str) -> None:
        """Read a case file using light IO mode.

        Parameters
        ----------
        file_name : str
            Case file name

        Raises
        ------
        RuntimeError
            If the launch arguments needed to start the background solver are
            unavailable.
        """

        if self._launcher_args is None:
            raise RuntimeError("launcher arguments are unavailable")

        self.settings.file.read(
            file_type="case", file_name=file_name, lightweight_setup=True
        )
        launcher_args = dict(self._launcher_args)
        launcher_args.pop("lightweight_mode", None)
        launcher_args["case_file_name"] = file_name
        self._bg_session_threads.append(
            threading.Thread(
                target=self._start_bg_session_and_sync, args=(launcher_args,)
            )
        )

    # The solver settings root is a group, so its state is dictionary-shaped.
    def get_state(self) -> DictStateType:
        """Return the current state of the solver settings as a dictionary."""
        return self.settings.get_state()

    def set_state(self, state: StateT | None = None, **kwargs: StateType) -> None:
        """Set the state of the object."""
        self.settings.set_state(state, **kwargs)

    def __call__(self) -> DictStateType:
        """Return the current settings state, like :meth:`get_state`."""
        return self.get_state()

    if not TYPE_CHECKING:

        def __getattribute__(self, item: str):
            if item.startswith("__") and item.endswith("__"):
                return super().__getattribute__(item)
            try:
                _connection = super().__getattribute__("_fluent_connection")
            except AttributeError:
                _connection = False
            if (
                _connection is None
                and item not in BaseSession._inactive_session_allow_list
            ):
                raise AttributeError(
                    f"'{type(self).__name__}' object has no attribute '{item}'"
                )
            try:
                return super().__getattribute__(item)
            except AttributeError:
                settings = super().__getattribute__("settings")
                if item in settings.child_names:
                    warnings.warn(
                        f"'{item}' is deprecated. Use 'settings.{item}' instead.",
                        DeprecatedSettingWarning,
                    )
                    return getattr(settings, item)
                raise

    def __dir__(self) -> list[str]:
        dir_list = set(super().__dir__()) - {
            "svar_data",
            "svar_info",
            "reduction",
        }
        return sorted(dir_list)

    # A runtime import of Meshing here would create a circular dependency.
    @no_runtime_type_check
    def switch_to_meshing(self) -> "Meshing":
        """Switch to meshing mode and return a meshing session object. Deactivate this
        object's public interface and streaming services.

        Returns
        -------
        Meshing

        Raises
        ------
        RuntimeError
            If Fluent version is less than 25.2.
        """
        fluent_connection = self._fluent_connection
        if fluent_connection is None:
            raise RuntimeError(
                "Cannot switch to meshing from an inactive solver session"
            )

        from ansys.fluent.core.utils.fluent_version import FluentVersion

        fluent_version = self.get_fluent_version()
        if fluent_version < FluentVersion.v252:
            raise RuntimeError(
                f"switch_to_meshing() requires Fluent 25.2 or later. "
                f"Current version: {fluent_version.value}"
            )

        from ansys.fluent.core.meshing.session.meshing import Meshing

        self.settings.switch_to_meshing_mode()
        for cb in fluent_connection.finalizer_cbs:
            cb()
        meshing_session = Meshing(
            fluent_connection=fluent_connection,
            scheme_eval=self.scheme,
            file_transfer_service=self._file_transfer_service,
        )
        self._fluent_connection = None
        self.__doc__ = (
            "The solver session is no longer usable after switching to meshing mode."
        )
        return meshing_session
