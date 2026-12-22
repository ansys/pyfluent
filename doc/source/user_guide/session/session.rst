.. vale Google.Spacing = NO

.. _ref_session_guide:

Using PyFluent sessions
=======================

To create a PyFluent session, use the ``from_<...>`` class methods on a session type, for
example :meth:`Solver.from_install() <ansys.fluent.core.execution.session.session.BaseSession.from_install>`,
:meth:`Solver.from_container() <ansys.fluent.core.execution.session.session.BaseSession.from_container>`,
:meth:`Solver.from_connection() <ansys.fluent.core.execution.session.session.BaseSession.from_connection>`, or
:meth:`Solver.from_pim() <ansys.fluent.core.execution.session.session.BaseSession.from_pim>`.
For full details, see :ref:`ref_launch_guide`.

For example, to launch a solver session from a local Fluent installation:

.. code:: python

  >>> from ansys.fluent.core import Solver
  >>> from ansys.fluent.core.examples import download_file
  >>> case_file_name = download_file("mixing_elbow.cas.h5", "pyfluent/mixing_elbow")
  >>> solver_session = Solver.from_install(case_file_name=case_file_name)

.. note::

  You can also use the lower-level :func:`launch_fluent() <ansys.fluent.core.execution.launcher.launcher.launch_fluent>`
  and :func:`connect_to_fluent() <ansys.fluent.core.execution.launcher.launcher.connect_to_fluent>` functions,
  but the ``from_<...>`` class methods are recommended for new code.


Solution mode sessions
----------------------

The above :obj:`~ansys.fluent.core.solver.session.solver.Solver` session object exposes a variety of Python child objects that provide access to the data
and functions of the connected Fluent session. A consistent interface style is maintained across those Python objects
and each object adopts a specific responsibility that is reflected in its particular interface. For instance,
the :obj:`~ansys.fluent.core.solver.session.solver.Solver` session provides child objects for solver settings and field data access respectively.
You can see these ``fields`` and ``settings`` children by executing ``dir(solver)``. You can discover the
children of ``fields`` and ``settings`` by calling ``dir(solver_session.fields)`` and ``dir(solver_session.settings)`` respectively,
and so on:

.. code:: python

  >>> solver_children = dir(solver_session)
  >>> settings = solver_session.settings
  >>> settings_children = dir(settings)
  >>> fields = solver_session.fields
  >>> fields_children = dir(fields)


You can call the Python ``help()`` function to find out more about each item in PyFluent. 

.. code:: python

  >>> help(solver_session.settings.file.read_case)


You can create additional PyFluent sessions. The following code creates a :obj:`~ansys.fluent.core.meshing.session.meshing.Meshing` mode
session that starts a second Fluent instance and is independent of your PyFluent :obj:`~ansys.fluent.core.solver.session.solver.Solver` session.

.. code:: python

  >>> from ansys.fluent.core import Meshing
  >>> meshing_session = Meshing.from_install()


A uniform interface exists across solver settings objects. For instance,
``get_state()`` and ``set_state()`` are ubiquitous methods, and ``allowed_values()``
is found on relevant items:

.. code:: python

  >>> viscous_model = settings.setup.models.viscous.model
  >>> viscous_model.get_state()
	'k-omega'
  >>> viscous_model.allowed_values()
	['inviscid', 'laminar', 'k-omega', ...]  # plus additional models
  >>> viscous_model.set_state(viscous_model.LAMINAR)
  >>> viscous_model.get_state()
    'laminar'

For the full set of settings metadata methods (``is_active()``, ``min()``, ``max()``,
and more), see :ref:`ref_solver_settings_guide`.

Some items in the solver settings object tree are methods that you call to request a particular
action in Fluent:

.. code:: python

  >>> solver_session.settings.solution.run_calculation.iterate(iter_count=100)


Note: You can find out more about solver settings objects here:
:ref:`ref_solver_settings_guide`. 

Objects under ``fields`` provide an interface with a style similar to
that of the ``settings`` objects:

.. code:: python

  >>> field_data = fields.field_data
  >>> from ansys.units import VariableCatalog
  >>> batch = field_data.new_batch()
  >>> add_scalar_fields = batch.add_scalar_fields_request
  >>> allowed_field_names = add_scalar_fields.field_name.allowed_values()
  >>> pprint(allowed_field_names[:min([len(allowed_field_names), 5])])
  ['abs-angular-coordinate',
   'absolute-pressure',
   'angular-coordinate',
   'anisotropic-adaption-cells',
   'aspect-ratio']
  >>> add_scalar_fields.surfaces.allowed_values()
  ['cold-inlet', 'hot-inlet', 'outlet', 'symmetry-xyplane', 'wall-elbow', 'wall-inlet']
  >>> add_scalar_fields(
  ...     field_name=VariableCatalog.ABSOLUTE_PRESSURE,
  ...     surfaces=['cold-inlet', 'hot-inlet', 'outlet', 'symmetry-xyplane', 'wall-elbow', 'wall-inlet'],
  ... )
  >>> pressure_fields = batch.get_fields()
  >>> solver_session.fields.reduction.sum_if(
  >>>     expression="AbsolutePressure",
  >>>     condition="AbsolutePressure > 0[Pa]",
  >>>     locations=[settings.setup.boundary_conditions.velocity_inlet["cold-inlet"]],
  >>>     weight="Area",
  >>> )
  15401477.28604886


Meshing mode sessions
---------------------

Meshing mode also provides an interface style that is consistent with the above interactions. Here is some
task-based meshing workflow code:

.. code:: python

  >>> watertight = meshing_session.watertight()
  >>> from ansys.fluent.core.examples import download_file
  >>> import_file_name = examples.download_file('mixing_elbow.pmdb', 'pyfluent/mixing_elbow')
  >>> import_geometry = watertight.import_geometry
  >>> import_geometry.file_name.set_state(import_file_name)
  >>> length_unit = import_geometry.length_unit
  >>> length_unit.get_state()
   "mm"
  >>> length_unit.allowed_values()
   ["m", "cm", "mm", "in", "ft", "um", "nm"]
  >>> length_unit.set_state("mm")
  >>> import_geometry()


Note: You can find out more about meshing workflows here:
:ref:`ref_new_meshing_workflows_guide`.

A :obj:`~ansys.fluent.core.meshing.session.meshing.Meshing` mode session object exposes additional child objects. For instance, ``meshing``
has ``fields`` and ``events`` children. Each has the same interface as the identically named
child of the :obj:`~ansys.fluent.core.solver.session.solver.Solver` session object respectively.

You can also create a :obj:`~ansys.fluent.core.meshing.session.pure_meshing.PureMeshing` session:


.. code:: python

  >>> from ansys.fluent.core import PureMeshing
  >>> pure_meshing = PureMeshing.from_install()


The only difference between the two meshing session types is that a pure session cannot be
switched to solution mode directly. The existence of the pure session type promotes creation
of minimal server images, which becomes significant in the context of containerization.


Context manager for active sessions
-----------------------------------

Use ``using(session)`` to make a session active within a ``with`` block. This
lets top-level settings objects and functions use that session without it being
passed explicitly each time. The active session is restored when the block
exits, including when an exception is raised.

For example:

.. code:: python

  >>> from ansys.fluent.core import using
  >>> from ansys.fluent.core.solver import ReadCase, Viscous
  >>> with using(solver_session):
  ...     ReadCase()(file_name=<case_file>)
  ...     print(Viscous().model())
  k-omega

.. note::

  Settings trees are inactive outside an active session. Set or query state inside ``with using(session)`` or
  pass the session explicitly via ``settings_source=...`` on the object.


Multiple sessions in one script
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

When working with multiple sessions in the same script, use separate ``with`` blocks to make each session active only
within its intended scope:

.. code:: python

  >>> from ansys.fluent.core import Solver
  >>> from ansys.fluent.core.examples import download_file
  >>> from ansys.fluent.core.solver import ReadCase, Viscous
  >>> solver_session_1 = Solver.from_install()
  >>> solver_session_2 = Solver.from_install()
  >>> case_file = download_file("mixing_elbow.cas.h5", "pyfluent/mixing_elbow")
  >>> with using(solver_session_1):
  ...     ReadCase()(file_name=case_file)
  ...     Viscous().model.set_state(Viscous().model.LAMINAR)
  ...     print(Viscous().model())
  laminar
  >>> with using(solver_session_2):
  ...     ReadCase()(file_name=case_file)
  ...     Viscous().model.set_state(Viscous().model.K_OMEGA)
  ...     print(Viscous().model())
  k-omega

Thread- and task-local behavior
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Each thread can set and use its own active session. Sessions set in one thread are not visible to other threads:

.. code:: python

  >>> import threading
  >>> from ansys.fluent.core import using
  >>> from ansys.fluent.core.solver import Viscous
  >>> def work(session):
  ...     with using(session):
  ...         print(Viscous().model())
  k-omega
  >>> t = threading.Thread(target=work, args=(solver_session,))
  >>> t.start(); t.join()

``using(session)`` is implemented with :class:`contextvars.ContextVar`, so the same isolation
also holds across ``asyncio`` tasks: each task gets its own copy of the active session context,
so concurrent tasks using different sessions do not interfere with each other.

Outside of a ``with using(session)`` block, pass sessions explicitly when operating on multiple sessions in the same scope
or when working with multi-threaded or asynchronous code.


Switching between sessions
--------------------------

You switch between meshing and solution modes by calling the :obj:`switch_to_solver() <ansys.fluent.core.meshing.session.meshing.Meshing.switch_to_solver>` method.


.. code:: python

  >>> switched_solver = meshing_session.switch_to_solver()


The ``switched_solver`` session uses the same Fluent instance that was previously used by the
:obj:`~ansys.fluent.core.meshing.session.meshing.Meshing` session, which is now unusable.

A similar action with the :obj:`~ansys.fluent.core.meshing.session.pure_meshing.PureMeshing` session raises an exception:


.. code:: python

  >>> failed_solver = pure_meshing.switch_to_solver() # raises an AttributeError!


Note: there is no method to switch back to meshing mode from solution mode.


Sharing cases between sessions
------------------------------

An alternative to mode switching is to transfer your case between sessions, an operation
that's allowed both for pure and for regular meshing sessions:


.. code:: python

  >>> pure_meshing.transfer_mesh_to_solvers(solvers=[solver, switched_solver])


Ending PyFluent sessions
------------------------

Just as PyFluent session objects start and exist independently within a single Python interpreter session,
each session can be ended independently of the others. Calling the ``exit()`` method on the :obj:`~ansys.fluent.core.solver.session.solver.Solver` and
:obj:`~ansys.fluent.core.meshing.session.pure_meshing.PureMeshing` session objects ends those PyFluent sessions and terminates the connected Fluent sessions:


.. code:: python

  >>> solver_session.exit()
  >>> pure_meshing.exit()


Each Fluent session terminates in this scenario because both PyFluent :ref:`Session <ref_session_guide>` objects were obtained by
using a ``from_<...>`` launch method (for example, :meth:`from_install() <ansys.fluent.core.execution.session.session.BaseSession.from_install>`).
If :meth:`from_connection() <ansys.fluent.core.execution.session.session.BaseSession.from_connection>` were used instead, the
Fluent session would not be terminated upon ``exit()`` by default.
For configurable cleanup behavior when attaching to an existing Fluent process,
use :func:`connect_to_fluent() <ansys.fluent.core.execution.launcher.launcher.connect_to_fluent>`
directly with its ``cleanup_on_exit`` parameter.

Session exiting can also happen implicitly when :ref:`Session <ref_session_guide>` objects are garbage collected. The same rules apply
regarding Fluent termination whether the exit is explicit via an ``<session>.exit()`` method call or implicit.
Implicit exiting occurs via the Python garbage collector. Calling ``session.exit()`` is equivalent to the session
being garbage collected:


.. code:: python

  >>> def run_solver():
  >>>     solver_session = Solver.from_install()
  >>>     # <insert some PyFluent solver actions>
  >>>     # solver is exited at the end of the function

When you end your Python interpreter session, all active PyFluent sessions are exited automatically.
