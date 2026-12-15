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

"""Internal base class for all meshing sessions.

This module is private.  Do not import from it directly; use
:class:`~ansys.fluent.core.meshing.session.pure_meshing.PureMeshing` or
:class:`~ansys.fluent.core.meshing.session.meshing.Meshing` instead.

Both leaf classes are lightweight and add no further public API beyond what
is defined here.  :class:`~ansys.fluent.core.meshing.session.pure_meshing.PureMeshing` targets deployments where meshing and
solving run as separate processes; ``Meshing`` additionally exposes
:meth:`~ansys.fluent.core.meshing.session.meshing.Meshing.switch_to_solver`.
"""

from collections.abc import Mapping
import functools
import logging
import os
from typing import TYPE_CHECKING, cast

from ansys.fluent.core._data_model_cache import DataModelCache, NameKey
from ansys.fluent.core._type_checking import no_runtime_type_check
from ansys.fluent.core._types import PathType
from ansys.fluent.core.connectivity.data_transfer import transfer_case
from ansys.fluent.core.connectivity.file_transfer_service import FileTransferStrategy
from ansys.fluent.core.connectivity.fluent_connection import FluentConnection
from ansys.fluent.core.diagnostics.exceptions import BetaFeaturesNotEnabled
from ansys.fluent.core.execution.session._shared import (
    _make_datamodel_module,
    _make_tui_module,
)
from ansys.fluent.core.execution.session.session import BaseSession
from ansys.fluent.core.module_config import config
from ansys.fluent.core.services.scheme_interpreter import SchemeInterpreter
from ansys.fluent.core.services.streaming_services.events_streaming import MeshingEvent
from ansys.fluent.core.utils.fluent_version import (
    get_version_for_file_name,
)

if TYPE_CHECKING:
    from collections.abc import Iterable

    from ansys.fluent.core.generated.v261.meshing.meshing import Root as meshing_root
    from ansys.fluent.core.generated.v261.meshing.meshing_utilities import (
        Root as meshing_utilities_root,
    )
    from ansys.fluent.core.generated.v261.meshing.meshing_workflow import (
        Root as meshing_workflow_root,
    )
    from ansys.fluent.core.generated.v261.meshing.part_management import (
        Root as partmanagement_root,
    )
    from ansys.fluent.core.generated.v261.meshing.pm_file_management import (
        Root as pmfilemanagement_root,
    )
    from ansys.fluent.core.generated.v261.meshing.tui import main_menu
    from ansys.fluent.core.generated.v261.object_model.preferences import (
        Root as preferences_root,
    )
    from ansys.fluent.core.generated.v261.object_model.workflow import (
        Root as workflow_root,
    )
    from ansys.fluent.core.meshing import meshing_workflow as current
    from ansys.fluent.core.meshing import meshing_workflow_old as legacy_workflows
    from ansys.fluent.core.solver.session.solver import Solver
    from ansys.fluent.core.workflow import Workflow
    from ansys.fluent.core.workflow_old import Workflow as LegacyWorkflow


pyfluent_logger = logging.getLogger("pyfluent.general")
datamodel_logger = logging.getLogger("pyfluent.datamodel")


# Most accessors return version-specific generated types (for example
# ``main_menu`` and ``meshing_root``) that are imported only for static type
# checking, so beartype cannot resolve them at runtime.
@no_runtime_type_check
class BaseMeshing(BaseSession):
    """Base class providing the full public API for all meshing sessions.

    Both :class:`~ansys.fluent.core.meshing.session.pure_meshing.PureMeshing` and
    :class:`~ansys.fluent.core.meshing.session.meshing.Meshing` inherit from this
    class and add no further public methods.
    """

    _rules = [
        "workflow",
        "meshing_workflow",
        "meshing",
        "MeshingUtilities",
        "PartManagement",
        "PMFileManagement",
    ]

    def __new__(cls, *args, **kwargs):
        if cls is BaseMeshing:
            raise TypeError(
                "BaseMeshing cannot be instantiated directly. "
                "Use Meshing or PureMeshing."
            )
        return super().__new__(cls)

    def __init__(
        self,
        fluent_connection: FluentConnection,
        scheme_eval: SchemeInterpreter,
        file_transfer_service: FileTransferStrategy | None = None,
        start_transcript: bool = True,
        launcher_args: Mapping[str, object] | None = None,
    ):
        """BaseMeshing session.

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
            event_type=MeshingEvent,
        )
        # Aliases required by _shared.py
        self._tui_service = self._datamodel_service_tui
        self._se_service = self._datamodel_service_se
        self._tui = None
        self._meshing = None
        self._meshing_utilities = None
        self._old_workflow = None
        self._meshing_workflow = None
        self._part_management = None
        self._pm_file_management = None
        self._preferences = None
        self._product_version = None
        self._current_workflow = None
        self._legacy: bool | None = None

        self.datamodel_streams = {}
        if self._datamodel_service_se._cache is not None:
            for rules in BaseMeshing._rules:
                self._datamodel_service_se._cache.set_config(
                    rules,
                    "name_key",
                    (
                        NameKey.DISPLAY
                        if DataModelCache.use_display_name
                        else NameKey.INTERNAL
                    ),
                )
                stream = fluent_connection._service_factory.object_model_streaming
                stream.register_callback(
                    functools.partial(
                        self._datamodel_service_se._cache.update_cache,
                        rules=rules,
                        version=self._datamodel_service_se._version,
                    )
                )
                self.datamodel_streams[rules] = stream
                stream.start(
                    rules=rules,
                    no_commands_diff_state=config.datamodel_use_nocommands_diff_state,
                )
                self._fluent_connection.register_finalizer_cb(stream.stop)

    @property
    def _version(self):
        """Fluent's product version."""
        if self._product_version is None:
            self._product_version = get_version_for_file_name(session=self)
        return self._product_version

    @property
    def tui(self) -> "main_menu":
        """Instance of ``main_menu`` on which Fluent's SolverTUI methods can be
        executed. See the :ref:`meshing TUI <ref_meshing_tui>` documentation for
        the complete hierarchy of menus, commands, and related TUI methods."""
        if self._tui is None:
            self._tui = _make_tui_module(self, "meshing")

        return cast("main_menu", self._tui)

    @property
    def meshing(self) -> "meshing_root":
        """Meshing object.

        See the :ref:`meshing datamodel <ref_meshing_datamodel_meshing>` for
        the complete hierarchy of meshing objects and operations.
        """
        if self._meshing is None:
            self._meshing = _make_datamodel_module(self, "meshing")
        return cast("meshing_root", self._meshing)

    @property
    def _meshing_utilities_root(self) -> "meshing_utilities_root":
        """Datamodel root of meshing_utilities."""
        return cast(
            "meshing_utilities_root", _make_datamodel_module(self, "MeshingUtilities")
        )

    @property
    def meshing_utilities(self) -> "meshing_utilities_root":
        """A wrapper over Fluent's meshing queries.

        See the :ref:`meshing utilities datamodel
        <ref_meshing_datamodel_meshing_utilities>` for the complete collection
        of available meshing operations.
        """
        if self._meshing_utilities is None:
            self._meshing_utilities = self._meshing_utilities_root
        return self._meshing_utilities

    @property
    def workflow(self) -> "workflow_root":
        """Datamodel root of workflow.

        See the :ref:`workflow datamodel <ref_meshing_datamodel_workflow>` for
        the complete hierarchy of workflow objects and operations.
        """
        if self._old_workflow is None:
            self._old_workflow = cast(
                "workflow_root", _make_datamodel_module(self, "workflow")
            )
        return self._old_workflow

    @property
    def meshing_workflow(self) -> "meshing_workflow_root":
        """Full API to meshing and meshing_workflow.

        See the :ref:`meshing workflow datamodel
        <ref_meshing_datamodel_meshing_workflow>` for the complete hierarchy
        of workflow tasks and operations.
        """
        if self._meshing_workflow is None:
            self._meshing_workflow = cast(
                "meshing_workflow_root",
                _make_datamodel_module(self, "meshing_workflow"),
            )
        return self._meshing_workflow

    def _watertight_workflow(
        self, initialize: bool = True, legacy: bool | None = None
    ) -> (
        "current.WatertightMeshingWorkflow | legacy_workflows.WatertightMeshingWorkflow"
    ):
        """Create a watertight meshing workflow.

        Parameters
        ----------
        initialize: bool, optional
            If True (default), initializes the workflow with default settings and
            prepares it for immediate use. If False, creates the workflow without
            initialization, useful when loading a saved state or applying custom
            configuration before starting.

        legacy : bool, optional
            If True, creates the legacy PyFluent-native interface.
            If False, creates the PyFluent-native interface.
            If None (default), uses the legacy PyFluent-native interface for Fluent versions up to 25R2
            and uses the PyFluent-native interface for later versions (since 26R1).

        Returns
        -------
        :class:`~ansys.fluent.core.meshing.meshing_workflow.WatertightMeshingWorkflow` or its legacy counterpart
            Watertight meshing workflow.
        """
        from ansys.fluent.core.meshing import WatertightMeshing

        self._legacy = legacy
        self._current_workflow = WatertightMeshing(
            self,
            initialize,
        )
        return self._current_workflow

    def _fault_tolerant_workflow(
        self, initialize: bool = True, legacy: bool | None = None
    ) -> "current.FaultTolerantMeshingWorkflow | legacy_workflows.FaultTolerantMeshingWorkflow":
        """Create a fault-tolerant meshing workflow.

        Parameters
        ----------
        initialize: bool, optional
            If True (default), initializes the workflow with default settings and
            prepares it for immediate use. If False, creates the workflow without
            initialization, useful when loading a saved state or applying custom
            configuration before starting.

        legacy : bool, optional
            If True, creates the legacy PyFluent-native interface.
            If False, creates the PyFluent-native interface.
            If None (default), uses the legacy PyFluent-native interface for Fluent versions up to 25R2
            and uses the PyFluent-native interface for later versions (since 26R1).

        Returns
        -------
        :class:`~ansys.fluent.core.meshing.meshing_workflow.FaultTolerantMeshingWorkflow` or its legacy counterpart
            Fault-tolerant meshing workflow.
        """
        from ansys.fluent.core.meshing import FaultTolerantMeshing

        self._legacy = legacy
        self._current_workflow = FaultTolerantMeshing(
            self,
            initialize,
        )
        return self._current_workflow

    def _two_dimensional_meshing_workflow(
        self, initialize: bool = True, legacy: bool | None = None
    ) -> "current.TwoDimensionalMeshingWorkflow | legacy_workflows.TwoDimensionalMeshingWorkflow":
        """Create a 2D meshing workflow.

        Parameters
        ----------
        initialize: bool, optional
            If True (default), initializes the workflow with default settings and
            prepares it for immediate use. If False, creates the workflow without
            initialization, useful when loading a saved state or applying custom
            configuration before starting.

        legacy : bool, optional
            If True, creates the legacy PyFluent-native interface.
            If False, creates the PyFluent-native interface.
            If None (default), uses the legacy PyFluent-native interface for Fluent versions up to 25R2
            and uses the PyFluent-native interface for later versions (since 26R1).

        Returns
        -------
        :class:`~ansys.fluent.core.meshing.meshing_workflow.TwoDimensionalMeshingWorkflow` or its legacy counterpart
            Two-dimensional meshing workflow.
        """
        from ansys.fluent.core.meshing import TwoDimensionalMeshing

        self._legacy = legacy
        self._current_workflow = TwoDimensionalMeshing(
            self,
            initialize,
        )
        return self._current_workflow

    def _topology_based_meshing_workflow(
        self, initialize: bool = True, legacy: bool | None = None
    ) -> "current.TopologyBasedMeshingWorkflow | legacy_workflows.TopologyBasedMeshingWorkflow":
        """Create a topology-based workflow (beta).

        Parameters
        ----------
        initialize: bool, optional
            If True (default), initializes the workflow with default settings and
            prepares it for immediate use. If False, creates the workflow without
            initialization, useful when loading a saved state or applying custom
            configuration before starting.

        legacy : bool, optional
            If True, creates the legacy PyFluent-native interface.
            If False, creates the PyFluent-native interface.
            If None (default), uses the legacy PyFluent-native interface for Fluent versions up to 25R2
            and uses the PyFluent-native interface for later versions (since 26R1).

        Returns
        -------
        :class:`~ansys.fluent.core.meshing.meshing_workflow.TopologyBasedMeshingWorkflow` or its legacy counterpart
            Topology-based meshing workflow.
        """
        from ansys.fluent.core.meshing import TopologyBasedMeshing

        self._legacy = legacy
        self._current_workflow = TopologyBasedMeshing(
            self,
            initialize,
        )
        return self._current_workflow

    def load_workflow(
        self,
        file_path: PathType,
        legacy: bool | None = None,
        initialize: bool = True,
    ) -> "current.LoadedWorkflow | legacy_workflows.LoadedWorkflow":
        """Load a previously saved meshing workflow from file.

        Restore the saved tasks, settings, and state. See the
        :ref:`worked example <ref_load_meshing_workflow_example>`.

        Parameters
        ----------
        file_path : str or PathType
            Path to the saved workflow file (typically with .wft extension).

        initialize: bool, optional
            If True (default), initializes the workflow with default settings and
            prepares it for immediate use. If False, creates the workflow without
            initialization, useful when loading a saved state or applying custom
            configuration before starting.

        legacy : bool, optional
            If True, creates the legacy PyFluent-native interface.
            If False, creates the PyFluent-native interface.
            If None (default), uses the legacy PyFluent-native interface for Fluent versions up to 25R2
            and uses the PyFluent-native interface for later versions (since 26R1).

        Returns
        -------
        :class:`~ansys.fluent.core.meshing.meshing_workflow.LoadedWorkflow` or its legacy counterpart
            Loaded meshing workflow.
        """
        from ansys.fluent.core.meshing import LoadMeshingWorkflow

        self._legacy = legacy
        self._current_workflow = LoadMeshingWorkflow(
            self,
            os.fspath(file_path),
            initialize,
        )
        return self._current_workflow

    def create_workflow(
        self, legacy: bool | None = None, initialize: bool = True
    ) -> "current.CreatedWorkflow | legacy_workflows.CreatedWorkflow":
        """Create a new blank meshing workflow for manual task configuration.

        Insert tasks in the order you need. See the
        :ref:`worked example <ref_create_meshing_workflow_example>`.

        Parameters
        ----------
        initialize: bool, optional
            If True (default), initializes the workflow with default settings and
            prepares it for immediate use. If False, creates the workflow without
            initialization, useful when loading a saved state or applying custom
            configuration before starting.

        legacy : bool, optional
            If True, creates the legacy PyFluent-native interface.
            If False, creates the PyFluent-native interface.
            If None (default), uses the legacy PyFluent-native interface for Fluent versions up to 25R2
            and uses the PyFluent-native interface for later versions (since 26R1).

        Returns
        -------
        :class:`~ansys.fluent.core.meshing.meshing_workflow.CreatedWorkflow` or its legacy counterpart
            Newly created meshing workflow.
        """
        from ansys.fluent.core.meshing import CreateMeshingWorkflow

        self._legacy = legacy
        self._current_workflow = CreateMeshingWorkflow(
            self,
            initialize,
        )
        return self._current_workflow

    def _get_current_workflow(
        self, legacy: bool | None = None
    ) -> "Workflow | LegacyWorkflow | None":
        """Return the active workflow; called by the current_workflow property."""
        from ansys.fluent.core.meshing import _fallback_check

        legacy = _fallback_check(self, legacy)

        # Define workflow type to factory method mapping
        workflow_factories = {
            "Watertight Geometry": self._watertight_workflow,
            "Fault-tolerant Meshing": self._fault_tolerant_workflow,
            "2D Meshing": self._two_dimensional_meshing_workflow,
            "Topology Based Meshing": self._topology_based_meshing_workflow,
            "Create New": self.create_workflow,
        }

        if legacy:
            from ansys.fluent.core.meshing.meshing_workflow_old import (
                get_current_workflow,
            )

            return get_current_workflow(
                meshing_root=self.meshing,
                current_workflow=self._current_workflow,
                workflow_factories=workflow_factories,
            )

        else:
            from ansys.fluent.core.meshing.meshing_workflow import (
                get_current_workflow,
            )

            return get_current_workflow(
                workflow_root=_make_datamodel_module(self, "meshing_workflow"),
                current_workflow=self._current_workflow,
                workflow_factories=workflow_factories,
                load_workflow_handle=self.load_workflow,
            )

    @property
    def PartManagement(self) -> "partmanagement_root":
        """Datamodel root of ``PartManagement``.

        See the :ref:`PartManagement datamodel
        <ref_meshing_datamodel_part_management>` for its complete hierarchy
        of objects and operations.
        """
        if self._part_management is None:
            self._part_management = cast(
                "partmanagement_root", _make_datamodel_module(self, "PartManagement")
            )
        return self._part_management

    @property
    def PMFileManagement(self) -> "pmfilemanagement_root":
        """Datamodel root of PMFileManagement.

        See the :ref:`PMFileManagement datamodel
        <ref_meshing_datamodel_pm_file_management>` for the complete hierarchy
        of objects and operations.
        """
        if self._pm_file_management is None:
            self._pm_file_management = cast(
                "pmfilemanagement_root",
                _make_datamodel_module(self, "PMFileManagement"),
            )
        return self._pm_file_management

    @property
    def preferences(self) -> "preferences_root":
        """Datamodel root of preferences.

        See the :ref:`preferences datamodel <ref_meshing_datamodel_preferences>`
        for the complete hierarchy of preference objects and operations.
        """
        if self._preferences is None:
            self._preferences = cast(
                "preferences_root", _make_datamodel_module(self, "preferences")
            )
        return self._preferences

    def watertight(
        self, legacy: bool | None = None
    ) -> (
        "current.WatertightMeshingWorkflow | legacy_workflows.WatertightMeshingWorkflow"
    ):
        """Start a workflow for meshing watertight CAD geometry.

        See the :ref:`watertight geometry example <ref_watertight_meshing_workflow_example>`.

        Parameters
        ----------
        legacy : bool, optional
            If True, returns the legacy PyFluent-native interface.
            If False, returns the PyFluent-native interface.
            If None (default), auto-selects based on Fluent version: legacy PyFluent-native for
            versions up to 25R2, PyFluent-native from 26R1 onwards.

        Returns
        -------
        :class:`~ansys.fluent.core.meshing.meshing_workflow.WatertightMeshingWorkflow` or its legacy counterpart
            Watertight meshing workflow.
        """
        return self._watertight_workflow(legacy=legacy)

    def fault_tolerant(
        self, legacy: bool | None = None
    ) -> "current.FaultTolerantMeshingWorkflow | legacy_workflows.FaultTolerantMeshingWorkflow":
        """Start a workflow for meshing CAD geometry with gaps or overlaps.

        See the :ref:`fault-tolerant example <ref_fault_tolerant_meshing_workflow_example>`.

        Parameters
        ----------
        legacy : bool, optional
            If True, returns the legacy PyFluent-native interface.
            If False, returns the PyFluent-native interface.
            If None (default), auto-selects based on Fluent version: legacy PyFluent-native for
            versions up to 25R2, PyFluent-native from 26R1 onwards.

        Returns
        -------
        :class:`~ansys.fluent.core.meshing.meshing_workflow.FaultTolerantMeshingWorkflow` or its legacy counterpart
            Fault-tolerant meshing workflow.
        """
        return self._fault_tolerant_workflow(legacy=legacy)

    def two_dimensional_meshing(
        self, legacy: bool | None = None
    ) -> "current.TwoDimensionalMeshingWorkflow | legacy_workflows.TwoDimensionalMeshingWorkflow":
        """Start a workflow for meshing two-dimensional geometry.

        See the :ref:`2D meshing example <ref_two_dimensional_meshing_workflow_example>`.

        Parameters
        ----------
        legacy : bool, optional
            If True, returns the legacy PyFluent-native interface.
            If False, returns the PyFluent-native interface.
            If None (default), auto-selects based on Fluent version: legacy PyFluent-native for
            versions up to 25R2, PyFluent-native from 26R1 onwards.

        Returns
        -------
        :class:`~ansys.fluent.core.meshing.meshing_workflow.TwoDimensionalMeshingWorkflow` or its legacy counterpart
            Two-dimensional meshing workflow.
        """
        return self._two_dimensional_meshing_workflow(legacy=legacy)

    def topology_based(
        self, legacy: bool | None = None
    ) -> "current.TopologyBasedMeshingWorkflow | legacy_workflows.TopologyBasedMeshingWorkflow":
        """Get the topology-based meshing workflow (beta feature).

        Parameters
        ----------
        legacy : bool, optional
            If True, returns the legacy PyFluent-native interface.
            If False, returns the PyFluent-native interface.
            If None (default), auto-selects based on Fluent version: legacy PyFluent-native for
            versions up to 25R2, PyFluent-native from 26R1 onwards.

        Raises
        ------
        BetaFeaturesNotEnabled
            If beta features are not enabled in the Fluent session.

        Returns
        -------
        :class:`~ansys.fluent.core.meshing.meshing_workflow.TopologyBasedMeshingWorkflow` or its legacy counterpart
            Topology-based meshing workflow.
        """
        if not self._is_beta_enabled:
            raise BetaFeaturesNotEnabled("Topology-based meshing")
        return self._topology_based_meshing_workflow(legacy=legacy)

    @property
    def current_workflow(self) -> "Workflow | LegacyWorkflow | None":
        """Get the active meshing workflow, or None if none is selected in the current interface."""
        return self._get_current_workflow()

    @property
    def legacy_current_workflow(self):
        """Get the currently active meshing workflow using the legacy implementation."""
        return self._get_current_workflow(legacy=True)

    def transfer_mesh_to_solvers(
        self,
        solvers: "Iterable[Solver]",
        file_type: str = "case",
        file_name_stem: str | None = None,
        num_files_to_try: int = 1,
        clean_up_mesh_file: bool = True,
        overwrite_previous: bool = True,
    ):
        """Transfer mesh to Fluent solver instances.

        Parameters
        ----------
        solvers : Iterable[Solver]
            Sequence of solver instances to transfer the case or mesh to.
        file_type : str, optional
            ``"case"`` or ``"mesh"``.  Default is ``"case"``.
        file_name_stem : str, optional
            Stem for the generated file name. If not specified (``None``),
            a default stem (``"temp_case_file"``) is used.
        num_files_to_try : int, optional
            Number of files to try to write, each with a different generated name. Default is ``1``.
        clean_up_mesh_file : bool, optional
            Whether to remove the file at the end. Defaults to ``True``.
        overwrite_previous : bool, optional
            Whether to overwrite the file if it already exists. Defaults to ``True``.
        """
        transfer_case(
            self,
            solvers,
            file_type,
            file_name_stem,
            num_files_to_try,
            clean_up_mesh_file,
            overwrite_previous,
        )
