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

"""Read monitor details from Fluent.

Use ``solver_session.monitors`` (:ref:`MonitorsManager <ref_monitor_manager>`)
to read or plot collected values or receive live updates.
"""

from ansys.fluent.core.services.abstract_monitors import AbstractMonitor


class Monitor(AbstractMonitor):
    """Access Fluent's monitor information and data stream directly."""

    def __init__(self, service):
        """Initialize Monitor."""
        self.service = service

    def get_monitors_info(self) -> dict:
        """List plot details, such as titles, axis labels, and curve names.

        For a single property, use
        :meth:`~ansys.fluent.core.services.streaming_services.monitor_streaming.MonitorsManager.get_monitor_set_prop`
        on your solver session's monitor manager.

        Returns
        -------
        dict
            A dictionary with one entry per monitor set, or an empty dictionary
            if Fluent reports no sets. These entries describe the plots, not
            the values collected during the calculation.

        Notes
        -----
        Each entry can contain the following details:

        * ``name``: The monitor-set name, also used as its key in the dictionary.
        * ``title``: Plot title.
        * ``xlabel`` and ``ylabel``: Horizontal and vertical axis labels.
        * ``monitors``: Names of the curves on the plot.
        * ``frequency``: How often Fluent records a value, given as text
          (for example, ``"1"``).
        * ``type``: What the plot tracks, such as residuals or solution values.
        * ``axis``: What the horizontal axis represents, such as iterations or time.
        * ``unitinfo``: Unit details, such as the unit name and its conversion
          factor and offset.

        Fluent can leave out details, for example ``"monitors"`` for a set
        without curves. The text used for ``"type"`` and ``"axis"`` can also
        vary. For example, the iteration axis is ``"Iteration"`` with the
        v0 protocol and ``"XAXIS_TYPE_ITERATION"`` with v1.

        Examples
        --------
        A residual set might be reported as:

        .. code-block:: python

            {
                "residual": {
                    "name": "residual",
                    "xlabel": "Iterations",
                    "monitors": ["continuity", "x-velocity"],
                }
            }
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
