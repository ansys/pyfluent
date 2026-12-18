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

"""Fluent solver session with Aero add-on (:class:`SolverAero`).

Inheritance
-----------
::

    BaseSession (private)
    └── Solver
        └── SolverAero      ← this class
"""

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, Literal, overload

from typing_extensions import Unpack

from ansys.fluent.core.connectivity.file_transfer_service import FileTransferStrategy
from ansys.fluent.core.connectivity.fluent_connection import FluentConnection
from ansys.fluent.core.services.object_model import PySimpleMenuGeneric
from ansys.fluent.core.services.scheme_interpreter import SchemeInterpreter
from ansys.fluent.core.solver.session.solver import Solver

if TYPE_CHECKING:
    from ansys.fluent.core.execution.launcher.container_launcher import (
        ContainerArgsWithoutDryRunMode,
    )
    from ansys.fluent.core.execution.launcher.pim_launcher import PIMArgsWithoutMode
    from ansys.fluent.core.execution.launcher.standalone_launcher import (
        StandaloneArgsWithoutDryRunMode,
    )
    from ansys.fluent.core.execution.session.session import BaseSession


class SolverAero(Solver):
    """Fluent solver session with the Aero add-on loaded.

    Extends :class:`~ansys.fluent.core.solver.session.solver.Solver` by loading the
    ``aero`` Scheme add-on at construction time and exposing the Aero project
    and simulation management API.  All attributes of
    :class:`~ansys.fluent.core.solver.session.solver.Solver` are available here.
    Fluent Aero supports only three-dimensional simulations.

    Attributes
    ----------
    aero
        Root of the Aero datamodel application object (``Case.App``).
    """

    @overload
    @classmethod
    def from_install(
        cls,
        *,
        dry_run: Literal[False] = False,
        **kwargs: Unpack["StandaloneArgsWithoutDryRunMode"],
    ) -> "BaseSession": ...

    @overload
    @classmethod
    def from_install(
        cls,
        *,
        dry_run: Literal[True],
        **kwargs: Unpack["StandaloneArgsWithoutDryRunMode"],
    ) -> tuple[str, str]: ...

    @classmethod
    def from_install(
        cls,
        *,
        dry_run: bool = False,
        **kwargs: Unpack["StandaloneArgsWithoutDryRunMode"],
    ) -> "BaseSession | tuple[str, str]":
        """Launch Fluent Aero from a local Fluent installation.

        Fluent Aero supports only 3D simulations. For launcher options, see
        :meth:`~ansys.fluent.core.execution.session.session.BaseSession.from_install`.
        """
        if dry_run:
            return super().from_install(dry_run=True, **kwargs)
        return super().from_install(dry_run=False, **kwargs)

    @overload
    @classmethod
    def from_container(
        cls,
        *,
        dry_run: Literal[False] = False,
        **kwargs: Unpack["ContainerArgsWithoutDryRunMode"],
    ) -> "BaseSession": ...

    @overload
    @classmethod
    def from_container(
        cls,
        *,
        dry_run: Literal[True],
        **kwargs: Unpack["ContainerArgsWithoutDryRunMode"],
    ) -> dict[str, Any]: ...

    @classmethod
    def from_container(
        cls,
        *,
        dry_run: bool = False,
        **kwargs: Unpack["ContainerArgsWithoutDryRunMode"],
    ) -> "BaseSession | dict[str, Any]":
        """Launch Fluent Aero in a container.

        Fluent Aero supports only 3D simulations. For launcher options, see
        :meth:`~ansys.fluent.core.execution.session.session.BaseSession.from_container`.
        """
        if dry_run:
            return super().from_container(dry_run=True, **kwargs)
        return super().from_container(dry_run=False, **kwargs)

    @classmethod
    def from_pim(
        cls,
        **kwargs: Unpack["PIMArgsWithoutMode"],
    ) -> "BaseSession":
        """Launch Fluent Aero using PyPIM.

        Fluent Aero supports only 3D simulations. For launcher options, see
        :meth:`~ansys.fluent.core.execution.session.session.BaseSession.from_pim`.
        """
        return super().from_pim(**kwargs)

    def __init__(
        self,
        fluent_connection: FluentConnection,
        scheme_eval: SchemeInterpreter,
        file_transfer_service: FileTransferStrategy | None = None,
        start_transcript: bool = True,
        launcher_args: Mapping[str, object] | None = None,
    ) -> None:
        """SolverAero session.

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
        )
        self._flserver_root = None
        # TODO: Update Aero DM
        scheme_eval.eval("(aero-load-addon)")

    def new_project(self, project_name: str) -> None:
        """Define a new project."""
        # TODO: Update Aero DM
        self.scheme.eval(f"""(prjapp-new-project-cb #f "{project_name}")""")

    def open_project(self, project_name: str) -> None:
        """Open a saved project."""
        # TODO: Update Aero DM
        self.scheme.eval(f"""(prjapp-project-open-project-cb #f "{project_name}")""")

    def new_simulation(self, case_file_name: str) -> None:
        """Add a new simulation by loading a case-file."""
        # TODO: Update Aero DM
        self.scheme.eval(
            f"""(gui-aero-project-add-workflow-cb #f "{case_file_name}" #f #f)"""
        )

    def open_simulation(self, simulation_file_name: str) -> None:
        """Open a saved simulation."""
        # TODO: Update Aero DM
        self.scheme.eval(
            f"""(aero-server-project-open-simulation "{simulation_file_name}")"""
        )

    @property
    def _flserver(self):
        """Root datamodel object."""
        # TODO: Have the generated files for this first before implementing this property
        return PySimpleMenuGeneric(service=self._se_service, rules="flserver")

    @property
    def aero(self) -> PySimpleMenuGeneric:
        """Instance of aero (Case.App) -> root datamodel object."""
        return self._flserver.Case.App
