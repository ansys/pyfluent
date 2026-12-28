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

"""Read and plot the values that Fluent monitors during a calculation."""

import threading

import numpy as np

from ansys.fluent.core.services.streaming_services.streaming import StreamingService


def _pandas():
    import pandas

    return pandas


class MonitorsManager(StreamingService):
    """Read, plot, or follow monitor values during a Fluent calculation.

    Use ``solver_session.monitors`` to work with this manager. A monitor set
    groups the curves on a plot, such as the equations on the residual plot.
    Choose what Fluent tracks through ``solver_session.settings.solution.monitor``.

    Parameters
    ----------
    session_id : str
        Session Identifier of the solver session.
    service : object
        Service the solver session uses to receive monitor values from Fluent.

    Notes
    -----
    Use ``register_callback()`` to run a function when any monitor set receives
    new values. The function receives only the arguments you provide when you
    register it, and it can run more than once per iteration. Keep callbacks
    short so PyFluent can keep receiving values. Start or stop collection and
    add or remove callbacks outside the callback function.

    By default, initializing the solution or loading data refreshes the list
    of monitor sets and starts collecting new values. Stopping collection does
    not erase values, but starting again replaces the previous history with
    an empty one. Registered callbacks stay registered.

    See :ref:`Using monitors <ref_monitors_guide>` for examples.
    """

    def __init__(self, session_id: str, service):
        """Create a monitor manager for a solver session."""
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
        """List the monitor sets available to read.

        Returns
        -------
        list[str]
            Names to pass to the monitor data and plot methods. The list can
            be empty before PyFluent finishes preparing monitors, even if the
            case already has report plots.
        """
        with self._lock:
            return list(self._data_frames)

    def get_monitor_set_prop(
        self, monitor_set_name: str, property: str
    ) -> str | int | list[str] | dict[str, str | float] | None:
        """Read a detail about a monitor set, such as its plot title.

        Parameters
        ----------
        monitor_set_name : str
            Name of the monitor set.
        property : str
            Detail to read. For example, use ``"title"`` for the plot title,
            ``"xlabel"`` for the horizontal axis label, or ``"monitors"`` for
            the names of the curves.
            See :meth:`~ansys.fluent.core.services.monitors.Monitor.get_monitors_info`
            for the full list.

        Returns
        -------
        str or int or list[str] or dict[str, str or float] or None
            The requested value, or ``None`` if the set or property is not found.

        Raises
        ------
        AttributeError
            If PyFluent has not yet read the monitor information from Fluent.
        """
        with self._lock:
            return self._monitors_info.get(monitor_set_name, {}).get(property)

    def get_monitor_set_plot(self, monitor_set_name, *args, **kwargs) -> None | object:
        """Plot the values collected for a monitor set.

        Parameters
        ----------
        monitor_set_name : str
            Name of the monitor set, as listed by ``get_monitor_set_names()``.
        args : Any
            Positional arguments passed to :meth:`pandas.DataFrame.plot`.
        kwargs : Any
            Plot options passed to :meth:`pandas.DataFrame.plot`, such as ``title``.

        Returns
        -------
        object or None
            The plot object depends on the pandas plotting backend. Returns
            ``None`` if no values have been collected for the set.

        Raises
        ------
        KeyError
            If the name is not listed by ``get_monitor_set_names()``.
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
        """Read the values collected for a monitor set.

        Parameters
        ----------
        monitor_set_name : str
            Name of the monitor set, as listed by ``get_monitor_set_names()``.
        start_index : int, optional
            Position of the first point to include, counting from zero.
            Use ``-1`` to start at the last point. This is a position in the
            collected data, not an iteration number.
        end_index : int or None, optional
            Stop before this position. The default, ``None``, includes all
            points from ``start_index`` to the end of the history.

        Returns
        -------
        tuple of numpy.ndarray and dict
            An array of x-axis values, such as iteration numbers, and a
            dictionary mapping each curve name to its y-values. Points are
            returned in the order they arrive, so an iteration number can
            appear more than once. If no points match, returns an empty array
            and an empty dictionary.

        Raises
        ------
        KeyError
            If the name is not listed by ``get_monitor_set_names()``.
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
        """Reload the list of monitors and start collecting new values.

        The solver calls this method by default after solution initialization
        or data loading. To restart collection yourself, call ``stop()`` and
        then ``start()``. Restarting clears the values collected so far.

        Parameters
        ----------
        session : object
            Solver session supplied by the event callback.
        event_info : object
            Information about the event that triggered the refresh.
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
