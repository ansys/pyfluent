.. _ref_events_guide:

.. vale Google.Spacing = NO

Observing events
================

Each session object has an ``events`` child of type :obj:`~ansys.fluent.core.services.streaming_services.events_streaming.EventsManager`. You can call
the ``events.register_callback()`` method in order to receive notifications of various events
occurring in Fluent. (The :obj:`~ansys.fluent.core.services.streaming_services.events_streaming.EventsManager` object calls each callback whenever a Fluent
event occurs, passing the relevant session object and event information as arguments to the
callback). The :obj:`~ansys.fluent.core.services.streaming_services.events_streaming.EventsManager` object is useful for solution monitoring and dynamic update
of graphics.

Supported events are enumerated by the PyFluent :obj:`~ansys.fluent.core.services.streaming_services.events_streaming.SolverEvent` and :obj:`~ansys.fluent.core.services.streaming_services.events_streaming.MeshingEvent` classes.

For interrupting and resuming calculations, including callback holds and
self-unregistration, see :ref:`ref_run_control`.

The following code triggers a callback at the end of every iteration.

.. code-block:: python

  >>> from ansys.fluent.core import SolverEvent, IterationEndedEventInfo
  >>>
  >>> def on_iteration_ended(session, event_info: IterationEndedEventInfo):
  >>>     print("Iteration ended. Index = ", event_info.index)
  >>>
  >>> callback_id = solver_session.events.register_callback(SolverEvent.ITERATION_ENDED, on_iteration_ended)

The general signature of the callback function is ``cb(session, event_info, <additional arguments>)``, where ``session`` is the session instance
and ``event_info`` instance holds information about the event. The event information classes for each event are documented in the
API reference of the :obj:`~ansys.fluent.core.services.streaming_services.events_streaming` module. See the callback function
``on_case_loaded_with_args()`` in the below examples for an example of how to pass additional arguments to the callback
function.


Examples
--------

This example registers a callback for the ``CASE_LOADED`` event, which fires whenever a
case file is read into the solver.

.. code-block:: python

  >>> from ansys.fluent.core import Solver, SolverEvent, examples
  >>> case_file_name = examples.download_file(
  >>>     "mixing_elbow.cas.h5", "pyfluent/mixing_elbow"
  >>> )
  >>> def on_case_loaded(session, event_info):
  >>>     on_case_loaded.loaded = True

  >>> on_case_loaded.loaded = False

  >>> solver_session = Solver.from_install()
  >>> solver_session.events.register_callback(SolverEvent.CASE_LOADED, on_case_loaded)

  >>> on_case_loaded.loaded
  False

  >>> solver_session.settings.file.read_case(file_name=case_file_name)

  >>> on_case_loaded.loaded
  True


This example registers three callbacks for the same ``CASE_LOADED`` event to show how to pass
positional and keyword arguments to callback functions:

1. A simple callback that sets a flag when the case is loaded.

2. A callback that accepts optional arguments (``x``, ``y``) before the standard parameters.

3. A callback that expects ``x`` and ``y`` after the standard parameters.

All three callbacks run, in order, whenever a case file is loaded.

.. code-block:: python

  >>> from ansys.fluent.core import Solver, SolverEvent, examples
  >>> case_file_name = examples.download_file(
  >>>     "mixing_elbow.cas.h5", "pyfluent/mixing_elbow"
  >>> )
  >>> def on_case_loaded(session, event_info):
  >>>     on_case_loaded.loaded = True

  >>> on_case_loaded.loaded = False

  >>> def on_case_loaded_with_args_optional_first(x, y, session, event_info):
  >>>     on_case_loaded_with_args_optional_first.state = dict(x=x, y=y)

  >>> on_case_loaded_with_args_optional_first.state = None

  >>> def on_case_loaded_with_args(session, event_info, x, y):
  >>>     on_case_loaded_with_args.state = dict(x=x, y=y)

  >>> on_case_loaded_with_args.state = None

  >>> solver_session = Solver.from_install()

  >>> solver_session.events.register_callback(SolverEvent.CASE_LOADED, on_case_loaded)
  >>> solver_session.events.register_callback(SolverEvent.CASE_LOADED, on_case_loaded_with_args_optional_first, 12, y=42)
  >>> solver_session.events.register_callback(SolverEvent.CASE_LOADED, on_case_loaded_with_args, 12, y=42)

  >>> on_case_loaded.loaded
  False

  >>> solver_session.settings.file.read_case(file_name=case_file_name)

  >>> on_case_loaded.loaded
  True
  >>> on_case_loaded_with_args_optional_first.state
  {'x': 12, 'y': 42}
  >>> on_case_loaded_with_args.state
  {'x': 12, 'y': 42}

Finally an advanced example that showcases how to integrate PyFluent's event handling with its
visualization capabilities.
It demonstrates how to automatically refresh visualizations in response to simulation events like
iteration progress, solution initialization, and data loading.

The script performs the following:

1. Configures two contour plots and a residual monitor using PyFluent-Visualization.

2. Registers a callback to refresh these contour plots every 5 iterations during the solver run using the ITERATION_ENDED event.

3. Registers callbacks for both the SOLUTION_INITIALIZED and DATA_LOADED events to refresh the graphics and residual plots once initialization or data import completes.

4. Demonstrates case load callbacks with and without custom arguments for both the meshing and solver contexts.

It highlights how to build an interactive, event-driven simulation monitoring workflow by seamlessly
combining Fluent’s event hooks with real-time visualization updates.

The example requires PyFluent-Visualization and assumes that ``solver_session``
has an initialized solution or data, a surface named ``symmetry``, and a
residual monitor. It also assumes that ``meshing_session`` is available for
the meshing case-load callback.

Run the setup on the visualization thread while its ``asyncio`` event loop is
running, for example in an asynchronous notebook cell. Event callbacks may run
on a worker thread, so the helper schedules refreshes on that event loop.
Long-running Fluent operations should run outside the event loop thread, for
example using ``asyncio.to_thread``, so scheduled refreshes can run.

.. note::
  Keep callbacks lightweight; long-running or CPU-heavy callback logic can block
  event processing and may interfere with timely communication with the Fluent
  server over gRPC.
  Scheduled UI refresh callbacks run only while the captured event loop is
  running.

.. code-block:: python

  >>> import asyncio
  >>> from functools import partial
  >>> from ansys.fluent.core import MeshingEvent, SolverEvent
  >>> from ansys.fluent.core import CaseLoadedEventInfo, DataLoadedEventInfo, SolutionInitializedEventInfo, IterationEndedEventInfo
  >>> from ansys.fluent.visualization import Contour, GraphicsWindow, Monitor, config
  >>>
  >>> config.interactive = True
  >>> loop = asyncio.get_running_loop()
  >>>
  >>> def execute_in_event_loop_threadsafe(f):
  >>>
  >>>     def cb(*args, **kwargs):
  >>>         par = partial(f, *args, **kwargs)
  >>>         loop.call_soon_threadsafe(par)
  >>>
  >>>     return cb
  >>>
  >>> contour1 = Contour(solver=solver_session, field="temperature", surfaces=["symmetry"])
  >>> contour2 = Contour(solver=solver_session, field="velocity-magnitude", surfaces=["symmetry"])
  >>> contour_window = GraphicsWindow()
  >>> contour_window.add_graphics(contour1, position=(0, 0))
  >>> contour_window.add_graphics(contour2, position=(0, 1))
  >>> contour_window.show()
  >>>
  >>> residual = Monitor(solver=solver_session, monitor_set_name="residual")
  >>> residual_window = GraphicsWindow()
  >>> residual_window.add_plot(residual)
  >>> residual_window.show()
  >>> 
  >>> @execute_in_event_loop_threadsafe
  >>> def auto_refresh_callback_iteration(session, event_info: IterationEndedEventInfo):
  >>>     if event_info.index % 5 == 0:
  >>>         contour_window.refresh(session.id)
  >>>         residual_window.refresh(session.id)
  >>>
  >>> callback_itr_id = solver_session.events.register_callback(SolverEvent.ITERATION_ENDED, auto_refresh_callback_iteration)
  >>>
  >>> @execute_in_event_loop_threadsafe
  >>> def initialize_call_back(session, event_info: SolutionInitializedEventInfo | DataLoadedEventInfo):
  >>>     contour_window.refresh(session.id)
  >>>     residual_window.refresh(session.id)
  >>>
  >>> callback_init_id = solver_session.events.register_callback(SolverEvent.SOLUTION_INITIALIZED, initialize_call_back)
  >>>
  >>> callback_data_read_id = solver_session.events.register_callback(SolverEvent.DATA_LOADED, initialize_call_back)
  >>>
  >>> def on_case_loaded(session, event_info: CaseLoadedEventInfo):
  >>>     print("Case loaded:", event_info.case_file_name)
  >>>
  >>> def on_case_loaded_with_args(session, event_info: CaseLoadedEventInfo, x, y):
  >>>     print(f"Case loaded with {x}, {y}: {event_info.case_file_name}")
  >>>
  >>> callback = meshing_session.events.register_callback(MeshingEvent.CASE_LOADED, on_case_loaded)
  >>>
  >>> callback_case = solver_session.events.register_callback(SolverEvent.CASE_LOADED, on_case_loaded)
  >>>
  >>> callback_case_with_args = solver_session.events.register_callback(SolverEvent.CASE_LOADED, on_case_loaded_with_args, 12, y=42)
  >>>