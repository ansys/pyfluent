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

"""Standalone REST-based solver session.

This module provides :class:`HttpSolver`, a lightweight solver session that
communicates with Fluent exclusively over the REST (HTTP) transport.  It is
completely independent of the gRPC infrastructure (:class:`~ansys.fluent.core.execution.session.session.BaseSession`,
:class:`~ansys.fluent.core.connectivity.fluent_connection.FluentConnection`, :class:`~ansys.fluent.core.services.ServiceFactory`, etc.).

Usage::

    >>> from ansys.fluent.core.solver.session.http_solver import HttpSolver
    >>> from ansys.fluent.core.rest.client import FluentRestClient
    >>>
    >>> client = FluentRestClient.connect(
    ...     url="http://127.0.0.1:5000", token="my-token"
    ... )
    >>> solver = HttpSolver(client)
    >>> solver.settings.setup.models.energy.enabled()
"""

from types import TracebackType

from ansys.fluent.core.rest.client import FluentRestClient
from ansys.fluent.core.services.rest_settings import RestSettings
from ansys.fluent.core.solver import flobject
from ansys.fluent.core.solver.flobject import Group
from ansys.fluent.core.utils.fluent_version import FluentVersion

# REST API is only available from Fluent 27.1 onward.
_DEFAULT_VERSION = "271"


class HttpSolver:
    """Standalone solver session backed by the Fluent REST API.

    Unlike the gRPC-based :class:`~ansys.fluent.core.solver.session.solver.Solver`,
    this class has **no** dependency on :class:`~ansys.fluent.core.execution.session.session.BaseSession`, :class:`~ansys.fluent.core.connectivity.fluent_connection.FluentConnection`,
    or any gRPC service.  Settings classes are built at runtime from
    ``get_static_info()`` — no generated settings module is required.

    Parameters
    ----------
    rest_client : FluentRestClient
        A connected REST client instance (see
        :meth:`FluentRestClient.connect`).
    version : str, optional
        Fluent version string (e.g. ``"271"``).  Defaults to ``"271"``
        since the REST API is only available from Fluent 27.1 onward.
    """

    def __init__(
        self, rest_client: FluentRestClient, version: str = _DEFAULT_VERSION
    ) -> None:
        self._rest_client = rest_client
        self._rest_settings_service = RestSettings(rest_client)
        self._version = version
        self._settings: Group | None = None

    @property
    def settings(self) -> Group:
        """Root settings object (built at runtime via REST ``get_static_info()``)."""
        if self._settings is None:
            self._settings = flobject.get_root(
                flproxy=self._rest_settings_service,
                version=self._version,
            )
        return self._settings

    def is_active(self) -> bool:
        """Whether the REST connection is still usable."""
        return self._rest_client is not None

    def get_fluent_version(self) -> FluentVersion:
        """Gets and returns the Fluent version of the connected REST server."""
        return FluentVersion(self._version)

    def exit(self) -> None:
        """Release the REST connection.

        Only client-side state is dropped; the Fluent server itself keeps
        running. This mirrors :meth:`BaseSession.exit` closely enough for
        fixture/context-manager teardown; moving it into a finalizer (as
        :class:`~ansys.fluent.core.execution.session.session.BaseSession` does) is left for the inheritance refactor.
        """
        self._rest_client = None
        self._settings = None

    def __enter__(self) -> "HttpSolver":
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_val: BaseException | None,
        exc_tb: TracebackType | None,
    ) -> None:
        self.exit()
