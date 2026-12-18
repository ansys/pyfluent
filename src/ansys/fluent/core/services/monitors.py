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

"""Low-level access to Fluent monitor metadata and gRPC streams.

Use :ref:`MonitorsManager <ref_monitor_manager>` for buffered samples and
callbacks on ``solver_session.monitors``. The gRPC backends are:

* ``ansys.fluent.core._grpc_services.monitor_service`` (v1 proto API)
* ``ansys.fluent.core._grpc_services.monitor_service_v0`` (v0 proto API)
"""

from ansys.fluent.core.services.abstract_monitors import AbstractMonitor


class Monitor(AbstractMonitor):
    """Monitor backed by the Monitor gRPC service."""

    def __init__(self, service):
        """Initialize Monitor."""
        self.service = service

    def get_monitors_info(self) -> dict:
        """Get monitors information.

        Parameters
        ----------
        None

        Returns
        -------
        dict
            Dictionary keyed by set name, or ``{}`` if Fluent reports no sets.
            Values describe the sets, not their streamed samples.

        Notes
        -----
        Each set can contain ``name``, ``title``, axis labels (``xlabel`` and
        ``ylabel``), a list of series names (``monitors``), ``frequency``,
        ``type``, ``axis``, and nested unit metadata (``unitinfo`` with keys
        such as ``name``, ``unit``, ``factor``, and ``offset``).

        Protobuf default-valued fields can be omitted. ``frequency`` is
        serialized as a decimal string. The v1 backend preserves the legacy
        keys ``xlabel``, ``ylabel``, and ``unitinfo``, but enum values can differ
        (for example, ``"Iteration"`` in v0 and ``"XAXIS_TYPE_ITERATION"`` in v1).

        Examples
        --------
        A residual set might be reported as:

        .. code-block:: python

            {"residual": {"name": "residual", "monitors": ["continuity"]}}
        """
        return self.service.get_monitors_info()

    def begin_streaming(self, request, started_evt, id, stream_begin_method):
        """Return a generator of raw protobuf responses.

        Iterating the generator opens the named RPC (normally
        ``"BeginStreaming"``) and sets ``started_evt``. Use the same stream
        ``id`` and method name to end the stream.
        """
        return self.service.begin_streaming(
            request, started_evt, id=id, stream_begin_method=stream_begin_method
        )

    def end_streaming(self, id, stream_begin_method) -> None:
        """Cancel and remove the stream registered under the given ID and method."""
        self.service.end_streaming(id, stream_begin_method)
