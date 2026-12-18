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

"""Lightweight Fluent solver session (:class:`SolverLite`).

Inheritance
-----------
::

    BaseSession (private)
    └── Solver
        └── SolverLite      ← this class
"""

from collections.abc import Mapping

from ansys.fluent.core.connectivity.fluent_connection import FluentConnection
from ansys.fluent.core.services.scheme_interpreter import SchemeInterpreter
from ansys.fluent.core.solver.session.solver import Solver


class SolverLite(Solver):
    """Lightweight Fluent solver session.

    Currently provides the same interface as
    :class:`~ansys.fluent.core.solver.session.solver.Solver` plus
    :meth:`switch_to_full_solver` to upgrade to a full solver session.

    .. note::
        This class is a work-in-progress.  Its feature set is expected to
        differ from :class:`~ansys.fluent.core.solver.session.solver.Solver` in a
        future release.
    """

    def __init__(
        self,
        fluent_connection: FluentConnection,
        scheme_eval: SchemeInterpreter,
        start_transcript: bool = True,
        launcher_args: Mapping[str, object] | None = None,
    ) -> None:
        """SolverLite session.

        Parameters
        ----------
            fluent_connection : FluentConnection
                Encapsulates a :class:`~ansys.fluent.core.connectivity.fluent_connection.FluentConnection`.
            scheme_eval: SchemeInterpreter
                Instance of :class:`~ansys.fluent.core.services.scheme_interpreter.SchemeInterpreter` to execute Fluent's scheme code on.
            start_transcript : bool, optional
                Whether to start the Fluent transcript in the client.
                The default is ``True``, in which case the Fluent transcript can be subsequently
                started and stopped using method calls on the ``Session`` object.
        """
        super().__init__(
            fluent_connection=fluent_connection,
            scheme_eval=scheme_eval,
            start_transcript=start_transcript,
            launcher_args=launcher_args,
        )

    # One can inherit methods from 'Solver' and re-define it here to make it unavailable in solver-Lite

    def switch_to_full_solver(self) -> Solver:
        """A switch to move to the full-solver session from solver-lite.

        Raises
        ------
        RuntimeError
            If the solver-lite session is inactive.
        """
        fluent_connection = self._fluent_connection
        if fluent_connection is None:
            raise RuntimeError("Cannot switch to full solver from an inactive session")

        solver_session = Solver(
            fluent_connection=fluent_connection,
            scheme_eval=self.scheme,
        )
        return solver_session
