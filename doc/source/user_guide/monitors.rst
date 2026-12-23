.. _ref_monitors_guide:

Using monitors
==============

Use residuals and report-definition values to track convergence while Fluent
solves. Configure what Fluent monitors through
``solver_session.settings.solution.monitor.residual`` and
``solver_session.settings.solution.monitor.report_plots``. For example, use
``report_plots.create(name=...)`` to add a plot and set its ``report_defs`` to
choose the report definitions it tracks.

``solver_session.monitors`` is a :ref:`MonitorsManager <ref_monitor_manager>`.
It reads samples produced by Fluent. A monitor set is a group of named series,
such as the equation residuals in ``"residual"``. For ``get_data()`` and
``set_data()`` on mesh zones rather than monitor samples, see
:ref:`working with solution variables <ref_solution_variable_data_guide>`.

Discover monitor sets
---------------------

Use :meth:`~ansys.fluent.core.services.streaming_services.monitor_streaming.MonitorsManager.get_monitor_set_names`
to discover which sets are ready for streaming. PyFluent normally prepares or
refreshes the stream asynchronously after solution initialization or data
loading. A configured report plot might not appear immediately, and a set
can appear before its first sample arrives.

This example reads a case and initializes a fresh solution. Don't reinitialize
just to prepare monitors when continuing a solution from loaded data.

.. code-block:: python

    from ansys.fluent.core import Solver, examples
    from ansys.fluent.core.utils.execution import timeout_loop

    solver_session = Solver.from_install(start_transcript=False)
    case_file = examples.download_file(
        file_name="exhaust_system.cas.h5", directory="pyfluent/exhaust_system"
    )
    solver_session.settings.file.read_case(file_name=case_file)
    solution = solver_session.settings.solution
    solution.initialization.hybrid_initialize()

    monitors = solver_session.monitors
    set_name = "residual"
    if not timeout_loop(lambda: set_name in monitors.get_monitor_set_names(), timeout=5):
        raise TimeoutError(f"Monitor set {set_name!r} is not available.")
    print(monitors.get_monitor_set_prop(set_name, "xlabel"))

For available metadata fields, see the
:meth:`low-level monitor service <ansys.fluent.core.services.monitors.Monitor.get_monitors_info>`.
The service returns metadata, not sample data.

Receive updates and read data
-----------------------------

Use :meth:`~ansys.fluent.core.services.streaming_services.monitor_streaming.MonitorsManager.register_callback`
to run a callback when a set receives a sample. Unlike a solver event callback,
it receives only the arguments supplied at registration. It is not scoped to a
set, so it can run several times in one iteration. Keep callbacks short because
they run on the streaming thread. Use the returned ID with
:meth:`~ansys.fluent.core.services.streaming_services.monitor_streaming.MonitorsManager.unregister_callback`
to remove the callback.

:meth:`~ansys.fluent.core.services.streaming_services.monitor_streaming.MonitorsManager.get_monitor_set_data`
returns an x-axis array and a dictionary mapping series names to y-axis arrays.
Slice bounds are sample positions, not iteration numbers; ``end_index`` is
exclusive. X-axis values can repeat.

.. code-block:: python

    def show_latest(name):
        x, series = monitors.get_monitor_set_data(name, start_index=-1)
        if x.size:
            print(x[-1], {key: values[-1] for key, values in series.items()})


    callback_id = monitors.register_callback(show_latest, set_name)
    try:
        solution.run_calculation.iterate(iter_count=10)
        if not timeout_loop(
            lambda: monitors.get_monitor_set_data(set_name, start_index=-1)[0].size > 0,
            timeout=5,
        ):
            raise TimeoutError(f"No samples received for {set_name!r}.")
    finally:
        monitors.unregister_callback(callback_id)

    plot = monitors.get_monitor_set_plot(set_name, title="Streamed residuals")

Plotting uses pandas and returns ``None`` for a set without samples. Its default
backend requires Matplotlib.

If you change the monitor configuration and need to reload the available sets,
call ``monitors.stop()`` followed by ``monitors.start()``. Restarting clears
previously collected samples but keeps registered callbacks.
