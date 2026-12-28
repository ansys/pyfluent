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

"""Module for monitors management."""

import threading

import numpy as np

from ansys.fluent.core.services.streaming_services.streaming import StreamingService


def _pandas():
    import pandas

    return pandas


class MonitorsManager(StreamingService):
    """Read streamed residuals and report-definition values.

    Get this manager from ``solver_session.monitors``. A monitor set groups
    named series. Configure sets through ``solver_session.settings.solution.monitor``;
    this manager does not provide a setter for samples.

    Parameters
    ----------
    session_id : str
        Session ID.
    service : object
        Monitor streaming backend supplied by the solver session.

    Notes
    -----
    Register callbacks with ``register_callback(callback, *args, **kwargs)``.
    Each callback receives only the arguments supplied at registration. It
    runs on the streaming thread, under the manager lock, after each set
    update. One response can update several sets and trigger several calls.
    Keep callbacks short and register, unregister, start, or stop outside
    the callback.

    By default the solver starts or restarts the stream on initialization
    and data loading. Restarting reloads set metadata and clears the sample
    buffer but keeps callbacks registered. Stopping alone keeps the buffer.
    See the :ref:`monitor guide <ref_monitors_guide>` for examples and
    :meth:`~ansys.fluent.core.services.monitors.Monitor.get_monitors_info`
    for the low-level metadata format.
    """

    def __init__(self, session_id: str, service):
        """__init__ method of MonitorsManager class."""
        super().__init__(
            stream_begin_method="BeginStreaming",
            target=MonitorsManager._process_streaming,
            streaming_service=service,
        )
        self._session_id: str = session_id
        self._lock_refresh: threading.Lock = threading.Lock()
        self._monitors_info = None
        self._data_frames = {}

    def get_monitor_set_names(self) -> list[str]:
        """List the monitor sets prepared for streaming.

        Returns
        -------
        list[str]
            Names of sets with series. The list can be empty before stream
            preparation even when report plots are configured.
        """
        with self._lock:
            return list(self._data_frames)

    def get_monitor_set_prop(
        self, monitor_set_name: str, property: str
    ) -> str | int | list[str] | dict[str, str | float] | None:
        """Read a metadata field for a monitor set.

        Parameters
        ----------
        monitor_set_name : str
            Name of the monitor set.
        property : str
            Metadata key, such as ``title``, ``xlabel``, or ``monitors``.
            See :meth:`~ansys.fluent.core.services.monitors.Monitor.get_monitors_info`
            for the supported fields and their values.

        Returns
        -------
        str or int or list[str] or dict[str, str or float] or None
            Value of the requested field, or ``None`` if the set or field is absent.

        Raises
        ------
        AttributeError
            If monitor metadata has not been loaded yet.
        """
        with self._lock:
            return self._monitors_info.get(monitor_set_name, {}).get(property)

    def get_monitor_set_plot(self, monitor_set_name, *args, **kwargs) -> None | object:
        """Get monitor set plot.

        Parameters
        ----------
        monitor_set_name : str
            Name of the monitor.
        args : Any
            Positional arguments forwarded to the pandas plotting method.
        kwargs : Any
            Keyword arguments forwarded to the pandas plotting method.

        Returns
        -------
        object or None
            Plot returned by :meth:`pandas.DataFrame.plot`, or ``None`` if the
            set has no samples.

        Raises
        ------
        KeyError
            If the set is not available for streaming.
        """
        with self._lock:
            df = self._data_frames[monitor_set_name]["df"]
            return None if df.empty else df.plot(*args, **kwargs)

    def get_monitor_set_data(
        self,
        monitor_set_name: str,
        start_index: int = 0,
        end_index: int | None = None,
    ) -> tuple[np.ndarray, dict[str, np.ndarray]]:
        """Read buffered samples for a monitor set.

        Parameters
        ----------
        monitor_set_name : str
            Name of the monitor set.
        start_index : int, optional
            Inclusive row position, defaulting to 0. Negative positions count
            from the end. Positions are not x-axis values.
        end_index : int or None, optional
            Exclusive row position. ``None`` reads through the end.

        Returns
        -------
        tuple of numpy.ndarray and dict
            X-axis values and a dictionary of y-value arrays keyed by series
            name. An empty slice returns an empty array and ``{}``. Samples
            are in arrival order and x-axis values can repeat.

        Raises
        ------
        KeyError
            If the set is not available for streaming.
        """
        with self._lock:
            df_data = self._data_frames[monitor_set_name]
            try:
                df = df_data["df"].iloc[start_index:end_index]
            except IndexError:
                return (np.array([]), {})
            return (
                (np.array([]), {})
                if df.empty
                else (
                    df.index.to_numpy(),
                    {column: df[column].to_numpy() for column in df.columns},
                )
            )

    def refresh(self, session, event_info) -> None:
        """Restart streaming with fresh metadata and empty sample buffers.

        The solver uses this handler for initialization and data-load events.
        To restart manually, call ``stop()`` and then ``start()``.

        Parameters
        ----------
        session : object
            Session object.
        event_info : object
            Event info object.

        Returns
        -------
        None
        """
        with self._lock_refresh:
            self.stop()
            self.start()

    def _prepare(self):
        self._update_dataframe()

    def _populate_dataframes(self, data_received, *args, **kwargs):
        for _, df_data in self._data_frames.items():
            df = df_data["df"]
            monitors = df_data["monitors"]
            monitor_data = []
            for monitor_name in monitors:
                if monitor_name not in data_received:
                    monitor_data = []
                    break
                monitor_data.append(data_received[monitor_name])

            if monitor_data:
                new_df = _pandas().DataFrame([monitor_data], columns=monitors)
                new_df.set_index("xvalues", inplace=True)
                if df.empty:
                    df_data["df"] = new_df
                else:
                    df_data["df"] = _pandas().concat([df, new_df])
                for callback_map in self._service_callbacks.values():
                    callback, args, kwargs = callback_map
                    callback(*args, **kwargs)

    def _update_dataframe(self):
        with self._lock:
            self._monitors_info = self._streaming_service.get_monitors_info()
            self._data_frames = {}
            for monitor_set_name, monitor_set_info in self._monitors_info.items():
                if "monitors" not in monitor_set_info:
                    continue
                self._data_frames[monitor_set_name] = {}
                monitors_name = list(monitor_set_info["monitors"]) + ["xvalues"]
                df = _pandas().DataFrame([], columns=monitors_name)
                df.set_index("xvalues", inplace=True)
                self._data_frames[monitor_set_name]["df"] = df
                self._data_frames[monitor_set_name]["monitors"] = monitors_name

    def _process_streaming(self, id, stream_begin_method, started_evt, *args, **kwargs):
        """Begin monitors streaming."""
        responses = self._streaming_service._process_streaming(
            *args,
            id=id,
            stream_begin_method=stream_begin_method,
            started_evt=started_evt,
            **kwargs,
        )
        while True:
            try:
                data_received = {}
                response = next(responses)
                x_axis_index, y_data = self._streaming_service.parse_streaming_response(
                    response
                )
                data_received["xvalues"] = x_axis_index
                data_received.update(y_data)
                with self._lock:
                    self._streaming = True
                    self._populate_dataframes(data_received, *args, **kwargs)
            except StopIteration:
                break
