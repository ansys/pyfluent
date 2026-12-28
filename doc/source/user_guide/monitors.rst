.. _ref_monitors_guide:

Using monitors
==============

Monitors in PyFluent allow you to dynamically observe the convergence of
your solution by tracking the values of solution variables and residuals.
They enable you to visualize the progress of the solver, helping ensure that
the solution is progressing as expected and allowing you to diagnose issues
early on.

Choose what Fluent tracks in ``solver_session.settings.solution.monitor``.
Use ``residual`` for residuals and ``report_plots`` to plot the values of report
definitions. To read the values Fluent records, use ``solver_session.monitors``
(:ref:`MonitorsManager <ref_monitor_manager>`).

Find available monitors
-----------------------

A *monitor set* is a group of curves on a plot. For example, the
``"residual"`` set can contain curves for continuity and velocity. The following
example lists the report plots in a case, then chooses ``"mass-bal-rplot"`` to
track the mass balance. The later examples show how to read its values after
a calculation or display them in a table while Fluent solves.

Initialize the solution if you are starting from a case file. If you have
already loaded solution data and want to continue the run, do not initialize
again just to use monitors.

.. code-block:: python

    from ansys.fluent.core import Solver, examples
    from ansys.fluent.core.utils.execution import timeout_loop

    solver_session = Solver.from_install(start_transcript=False)
    case_file = examples.download_file(
        file_name="exhaust_system.cas.h5", directory="pyfluent/exhaust_system"
    )
    solver_session.settings.file.read_case(file_name=case_file)
    solution = solver_session.settings.solution
    print(sorted(solution.monitor.report_plots()))
    solution.initialization.hybrid_initialize()

    monitors = solver_session.monitors
    monitor_name = "mass-bal-rplot"
    if not timeout_loop(
        lambda: monitor_name in monitors.get_monitor_set_names(), timeout=10
    ):
        raise TimeoutError(f"Monitor {monitor_name!r} is not available.")
    print(sorted(monitors.get_monitor_set_names()))

:meth:`~ansys.fluent.core.services.streaming_services.monitor_streaming.MonitorsManager.get_monitor_set_names`
lists the sets available to read. A report plot can be configured before it
appears in this list. After initialization or loading solution data, it can take a
moment for the list to update.

Read and plot monitor values
----------------------------

Run a few iterations and read the values. You do not need a callback to do
this. Wait for the first value, since Fluent can finish a short calculation
before PyFluent receives the monitor data.

.. code-block:: python

    solution.run_calculation.iterate(iter_count=10)
    if not timeout_loop(
        lambda: monitors.get_monitor_set_data(monitor_name, start_index=-1)[0].size > 0,
        timeout=10,
    ):
        raise TimeoutError(f"No values received for {monitor_name!r}.")

    iterations, values = monitors.get_monitor_set_data(monitor_name)
    print(iterations)
    print(values)

For this case,
:meth:`~ansys.fluent.core.services.streaming_services.monitor_streaming.MonitorsManager.get_monitor_set_data`
returns the iteration numbers and a dictionary with one array of values per
curve. To get only the latest five recorded points, pass ``start_index=-5``.
This counts points, not iterations: Fluent can send more than one point for
the same iteration.

To plot the values in Python, use
:meth:`~ansys.fluent.core.services.streaming_services.monitor_streaming.MonitorsManager.get_monitor_set_plot`.
The default plotting option requires Matplotlib. Use
:meth:`~ansys.fluent.core.services.streaming_services.monitor_streaming.MonitorsManager.get_monitor_set_prop`
to read details such as ``"title"`` or ``"xlabel"``.

.. code-block:: python

    print(monitors.get_monitor_set_prop(monitor_name, "xlabel"))
    monitors.get_monitor_set_plot(monitor_name, title="Mass balance")

Display a table during the calculation
--------------------------------------

To see values as they arrive, use
:meth:`~ansys.fluent.core.services.streaming_services.monitor_streaming.MonitorsManager.register_callback`.
A callback is a Python function that PyFluent calls when any monitor set
receives new values. The function receives only the arguments you provide
when you register it; here, that argument is ``monitor_name``.

Use the following example instead of running the calculation in the previous
section. It uses pandas to print a row when it sees a new iteration of the
mass-balance plot and skips repeated iteration numbers.

.. code-block:: python

    from threading import Event

    import pandas as pd

    first_update = Event()
    shown_iterations = set()

    def show_latest(name):
        iterations, values = monitors.get_monitor_set_data(name, start_index=-1)
        if not iterations.size or iterations[0] in shown_iterations:
            return
        shown_iterations.add(iterations[0])
        table = pd.DataFrame(values, index=pd.Index(iterations, name="Iteration"))
        print(table.to_string())
        first_update.set()

    callback_id = monitors.register_callback(show_latest, monitor_name)
    try:
        solution.run_calculation.iterate(iter_count=10)
        if not first_update.wait(timeout=10):
            raise TimeoutError(f"No values received for {monitor_name!r}.")
    finally:
        monitors.unregister_callback(callback_id)

Keep callbacks short so PyFluent can continue receiving values. Use
:meth:`~ansys.fluent.core.services.streaming_services.monitor_streaming.MonitorsManager.unregister_callback`
to stop live updates to your table. PyFluent continues collecting monitor values
after you remove the callback.

If monitor values are missing
-----------------------------

* **The plot is not listed:** Check that the report plot is configured in
  Fluent. After initialization or loading solution data, wait for the list
  to update.
* **The plot is listed but empty:** Run the calculation and wait for Fluent to
  record a value. Until then, reading returns an empty array and dictionary,
  and plotting returns ``None``.
* **Reading or plotting raises ``KeyError``:** Check the plot name against
  ``get_monitor_set_names()``. For example, the name of the mass-balance report
  definition is not the name of its report plot.

If you change which report plots Fluent tracks, call ``monitors.stop()`` and
then ``monitors.start()`` to reload the list. Save any values you want to keep
before restarting: starting again clears the values collected so far but
keeps your callbacks registered.

For reading or setting solution variables on mesh zones rather than tracking
values over a calculation, see
:ref:`working with solution variables <ref_solution_variable_data_guide>`.
