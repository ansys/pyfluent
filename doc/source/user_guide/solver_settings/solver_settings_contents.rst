.. _ref_solver_settings_guide:

Solver settings objects
=======================

Start a :ref:`solver session <ref_ansys_fluent_core_solver_session>` and use
``solver_session.settings`` to configure and run Fluent. The
:ref:`settings root <ref_root>` lists the available settings and commands.

.. code-block:: python

  >>> from ansys.fluent.core.solver.session import Solver
  >>> solver_session = Solver.from_install()
  >>> file = solver_session.settings.file
  >>> setup = solver_session.settings.setup
  >>> solution = solver_session.settings.solution
  >>> results = solver_session.settings.results

Access a setting directly
-------------------------

If you know the setting you need, you can import its class instead of walking
the hierarchy. For example, in a case with a velocity inlet named ``inlet-1``,
both paths below refer to the same boundary condition:

.. code-block:: python

  >>> from ansys.fluent.core.solver import VelocityInlet
  >>> inlet1 = setup.boundary_conditions.velocity_inlet["inlet-1"]
  >>> inlet1 = VelocityInlet(settings_source=solver_session, name="inlet-1")

See the :ref:`direct-access settings catalog <ref_solver_settings_classes>` for
the available classes.


Exposure levels
---------------

Every solver settings object, command, query, and command/query argument has an
assigned exposure level: alpha, beta, or stable. You can query an exposed settings
object's assigned exposure level with the ``exposure_level`` attribute.

.. code-block:: python

  >>> solver_session.settings.setup.exposure_level
  <ExposureLevel.STABLE: 'stable'>

By default, only stable objects are exposed. Use ``settings.set_exposure_level()`` on
the settings root to expose beta or alpha objects.

.. code-block:: python

  >>> from ansys.fluent.core.solver.flobject import ExposureLevel
  >>> solver_session.settings.set_exposure_level(ExposureLevel.STABLE)

The available levels are:

- ``ExposureLevel.STABLE``: Shows only stable objects.
- ``ExposureLevel.BETA``: Shows stable and beta objects.
- ``ExposureLevel.ALPHA``: Shows stable, beta, and alpha objects.

.. note::
  Exposure level settings are strictly session-based: they are not retained or
  carried over from one session to the next, and each new session defaults to
  exposing only stable items unless a different exposure level is explicitly
  configured for that session.

Show beta objects
~~~~~~~~~~~~~~~~~

.. code-block:: python

  >>> from ansys.fluent.core.solver.flobject import ExposureLevel
  >>> solver_session.settings.set_exposure_level(ExposureLevel.BETA)

After enabling beta exposure, beta settings objects, commands, queries, and
command/query arguments become accessible.

Show alpha objects
~~~~~~~~~~~~~~~~~~

.. code-block:: python

  >>> solver_session.settings.set_exposure_level(ExposureLevel.ALPHA)

This also keeps beta objects visible.

.. note::

  - ``set_exposure_level()`` is available only on the settings root.

  .. code-block:: python

    >>> from ansys.fluent.core.solver.flobject import ExposureLevel
    >>> solver_session.settings.set_exposure_level(ExposureLevel.BETA)
    >>> solver_session.settings.setup.set_exposure_level(ExposureLevel.BETA)
    Traceback (most recent call last):
    ...
    AttributeError: ...

  - If you try to access a hidden object before enabling the required exposure
    level, an ``AttributeError`` is raised.


Types of settings objects
-------------------------

.. vale Google.Spacing = NO

A settings object can be one of the primitive types: :obj:`~ansys.fluent.core.solver.flobject.Integer`,
:obj:`~ansys.fluent.core.solver.flobject.Real`,
:obj:`~ansys.fluent.core.solver.flobject.String`, and
:obj:`~ansys.fluent.core.solver.flobject.Boolean`. A settings object can also be one of the three types
of container objects: :obj:`~ansys.fluent.core.solver.flobject.Group`,
:obj:`~ansys.fluent.core.solver.flobject.NamedObject`, and
:obj:`~ansys.fluent.core.solver.flobject.ListObject`.

- A :obj:`~ansys.fluent.core.solver.flobject.Group` is a static container with predefined child objects
  accessed as attributes. For example, ``solver_session.settings.setup.models.energy``
  accesses energy settings through three nested ``Group`` objects:
  :obj:`~ansys.fluent.core.generated.v261.solver.settings.setup`,
  :obj:`~ansys.fluent.core.generated.v261.solver.settings.models_1`, and
  :obj:`~ansys.fluent.core.generated.v261.solver.settings.energy`.
  Use ``<Group>.child_names`` to list the names of its child objects.

- The :obj:`~ansys.fluent.core.solver.flobject.NamedObject` type is a container holding dynamically
  created named objects. For
  a given ``NamedObject`` container, each contained object is of the same
  specific type. A given named object can be accessed using the index operator. For example,
  ``solver_session.settings.setup.boundary_conditions.velocity_inlet['inlet2']`` yields a ``velocity_inlet``
  object with the name ``inlet2``, assuming it exists. The current list of named object
  children can be accessed via ``<NamedObject>.get_object_names()``.

- The :obj:`~ansys.fluent.core.solver.flobject.ListObject` type is a container holding dynamically
  created, unnamed objects of
  its specified child type (accessible via a ``child_object_type`` attribute) in a
  :term:`sequence`\. ``ListObject`` behaves much like a tuple though it supports :meth:`object.__setitem__`.
  Children of a ``ListObject`` object can be accessed using the index operator.
  For example, ``solver_session.settings.setup.cell_zone_conditions.fluid['fluid-1'].sources.terms['mass'][2]``
  refers to the third (starting from index 0) mass source entry for the fluid zone
  named ``fluid-1``.
.. vale Google.Spacing = YES


Object state
------------
You can access the state of any object by "calling" it. This returns the state of the children
as a dictionary for ``Group`` and ``NamedObject`` types or as a list for ``ListObject`` types:

.. code-block::

  >>> from ansys.fluent.core.solver import Viscous
  >>> viscous = Viscous(settings_source=solver_session)
  >>> viscous.model()
  'k-epsilon-standard'


.. code-block::

  >>> from ansys.fluent.core.solver import Energy, VelocityInlet
  >>> energy = Energy(settings_source=solver_session)
  >>> from pprint import pprint
  >>> pprint (energy(), width=1)
  {'enabled': True,
   'inlet_diffusion': True,
   'kinetic_energy': False,
   'pressure_work': False,
   'viscous_dissipation': False}
  >>> inlet1 = VelocityInlet(settings_source=solver_session, name="inlet1")
  >>> inlet1.vmag.constant()
  10.0


To modify an object's state, call its ``set_state()`` method. For ``Group`` and
``NamedObject`` types, the state value is a dictionary. For the ``ListObject``
type, the state value is a list. Attribute assignment to set state is deprecated
and emits a warning. Indexed assignment remains supported.

.. code-block::

  >>> from ansys.fluent.core.solver import Energy, VelocityInlet, Viscous
  >>> viscous = Viscous(settings_source=solver_session)
  >>> viscous.model.set_state(viscous.model.LAMINAR)
  >>> energy = Energy(settings_source=solver_session)
  >>> energy.enabled.set_state(False)
  >>> inlet1 = VelocityInlet(settings_source=solver_session, name="inlet1")
  >>> inlet1.vmag.constant.set_state(14)


You can also access the state of an object with the ``get_state()`` method.

``Real`` and ``RealList`` settings objects can incorporate units alongside values. If an object
supports units, you can retrieve its value and units as an ``ansys.units.Quantity`` object using
the ``as_quantity()`` method. Alternatively, you can obtain the same information as a tuple by
calling the ``state_with_units()`` method. You can call the ``state_with_units()`` method on a
container object. It returns a dictionary where relevant values are represented as tuples containing
the value and units.

Both ``ansys.units.Quantity`` objects and value-unit tuples can be used with the
``set_state()`` method of ``Real`` or ``RealList`` objects.

.. code-block::

  >>> diam_obj = hydraulic_diameter.as_quantity()
  >>> diam_tup = hydraulic_diameter.state_with_units()
  >>> assert diam_tup == (diam_obj.value, diam_obj.units.name)
  >>> hydraulic_diameter.set_state(2.0 * diam_obj)
  >>> assert hydraulic_diameter.units == diam_obj.units


You can print the current state in a simple text format with the
``print_state`` method. For example, assume you entered:

.. code-block::

  >>> from ansys.fluent.core.solver import Models
  >>> models = Models(settings_source=solver_session)
  >>> models.print_state()


The following output is returned:

.. code-block::

  viscous :
    k_epsilon_model : standard
    near_wall_treatment : standard-wall-fn?
    model : k-epsilon-standard
    options :
      viscous_heating : False
      curvature_correction : False
      production_kato_launder : False
      production_limiter : False
  energy :
    enabled : True
    pressure_work : False
    viscous_dissipation : False
    inlet_diffusion : True
    kinetic_energy : False
  multiphase :
    number_of_phases : 0
    models : none

Commands
--------
Commands are methods of settings objects that you use to modify the state of
the application. For example, the ``hybrid_initialize()`` method of
``solution.initialization`` initializes the solution using the hybrid
initialization method. The ``command_names`` attribute of a settings object
provides the names of its commands.

If keyword arguments are needed, you can use commands to pass them. To access a
list of valid arguments, use the ``arguments`` attribute. If you do not specify
an argument, its default value is used. Arguments are also settings objects
and can be of either primitive or container type.

Additional metadata
-------------------
Settings object methods are provided to access some additional metadata. There are
a number of explicit methods and two generic methods: ``get_attr()`` and ``get_attrs()``.

The following examples access the list of allowed values for a particular state of
the viscous model. All string and string list objects have an ``allowed_values()``
method, which returns a list of allowed string values if such a constraint currently applies
for that object or returns ``None`` otherwise.


.. code-block::

  >>> from ansys.fluent.core.solver import Viscous
  >>> viscous = Viscous(settings_source=solver_session)
  >>> viscous.model.allowed_values()
  ['inviscid', 'laminar', 'k-epsilon-standard', 'k-omega-standard', 'mixing-length', 'spalart-allmaras', 'k-kl-w', 'transition-sst', 'reynolds-stress', 'scale-adaptive-simulation', 'detached-eddy-simulation', 'large-eddy-simulation']


.. code-block::

  >>> from ansys.fluent.core.solver import Viscous
  >>> viscous = Viscous(settings_source=solver_session)
  >>> viscous.model.get_attr('allowed-values')
  ['inviscid', 'laminar', 'k-epsilon-standard', 'k-omega-standard', 'mixing-length', 'spalart-allmaras', 'k-kl-w', 'transition-sst', 'reynolds-stress', 'scale-adaptive-simulation', 'detached-eddy-simulation', 'large-eddy-simulation']


.. code-block::

  >>> from ansys.fluent.core.solver import Viscous
  >>> viscous = Viscous(settings_source=solver_session)
  >>> viscous.model.get_attrs(['allowed-values'])
  {'allowed-values': ['inviscid', 'laminar', 'k-epsilon', 'k-omega', 'mixing-length', 'spalart-allmaras', 'k-kl-w', 'transition-sst', 'reynolds-stress', 'scale-adaptive-simulation', 'detached-eddy-simulation', 'large-eddy-simulation']}


For single-string settings with static allowed values, ``get()`` returns the
current value as a string-like constant when one is available. The ``set``
object provides methods for static values currently allowed by Fluent. For
reference, use the generated setting constant when setting a value; string values
remain accepted. For example, ``model.set_state(model.LAMINAR)`` sets the
laminar model.

In Fluent 2027 R1 or later, with the turbulence model active and ``laminar``
currently allowed:

.. code-block:: python

  >>> model = solver_session.settings.setup.models.turbulence.model
  >>> model.set_state("k-omega")
  >>> model.get() == model.K_OMEGA
  True
  >>> "laminar" in dir(model.set)
  True
  >>> model.set.laminar()
  >>> model.get()
  'laminar'

Some symbolic allowed values have descriptive names to avoid collisions. For
example, a plot line pattern value of ``"-.-."`` is available as the
``DASH_DOT`` constant and, when currently allowed, the ``set.dash_dot()`` method.


These examples accesses the list of zone surfaces:

.. code-block::

  >>> solver_session.settings.solution.report_definitions.flux["mass_flow_rate"] = {}
  >>> solver_session.settings.solution.report_definitions.flux["mass_flow_rate"].boundaries.allowed_values()
  ['symmetry-xyplane', 'hot-inlet', 'cold-inlet', 'outlet', 'wall-inlet', 'wall-elbow', 'interior--elbow-fluid']


.. code-block::

  >>> solver_session.settings.solution.report_definitions.flux["mass_flow_rate"] = {}
  >>> solver_session.settings.solution.report_definitions.flux["mass_flow_rate"].boundaries.get_attr("allowed-values")
  ['symmetry-xyplane', 'hot-inlet', 'cold-inlet', 'outlet', 'wall-inlet', 'wall-elbow', 'interior--elbow-fluid']


.. code-block::

  >>> solver_session.settings.solution.report_definitions.flux["mass_flow_rate"] = {}
  >>> solver_session.settings.solution.report_definitions.flux["mass_flow_rate"].boundaries.get_attrs(["allowed-values"])
  {'allowed-values': ['symmetry-xyplane', 'hot-inlet', 'cold-inlet', 'outlet', 'wall-inlet', 'wall-elbow', 'interior--elbow-fluid']}


The following table contains metadata names, corresponding methods to access this metadata, whether the method can return None, applicable object types, and returned data types:

==================  ==================  =================  =====================  ====================
Metadata name       Method              Can return None    Type applicability     Metadata type
==================  ==================  =================  =====================  ====================
``is-active?``      ``is_active``       no                 all                    ``bool``
``is-read-only?``   ``is_read_only``    no                 all                    ``bool``
``default-value``   ``default``         yes                all primitives         type of primitive
``allowed-values``  ``allowed_values``  yes                ``str``, ``str list``  ``str list``
``min``             ``min``             yes                ``int``, ``float``     ``int`` or ``float``
``max``             ``max``             yes                ``int``, ``float``     ``int`` or ``float``
==================  ==================  =================  =====================  ====================


Using the ``get_attr()`` method requires knowledge of metadata names, their applicability, and
the ability to interpret the raw values of the metadata. You can avoid all these issues by
using the explicitly named methods. Note also that the metadata is dynamic, which means
values can change based on the application state. A ``None`` value signifies that no value
is currently designated for this metadata.


This simple example shows you how to use a number of these explicit metadata access methods
in a single solver session:

.. code-block::

  >>> from ansys.fluent.core.examples.downloads import download_file
  >>> from ansys.fluent.core.solver.session import Solver
  >>> from ansys.fluent.core.solver import Viscous, VelocityInlet
  >>> from pprint import pprint
  >>> import_file_name = download_file("mixing_elbow.msh.h5", "pyfluent/mixing_elbow")
  >>> solver_session = Solver.from_install()
  >>> read_file = solver_session.settings.file.read
  >>> read_file(file_type=read_file.file_type.CASE, file_name=import_file_name)
  Fast-loading...
  ...Done
  >>> viscous = Viscous(settings_source=solver_session)
  >>> viscous.is_active()
  True
  >>> viscous.model.is_read_only()
  False
  >>> viscous.model.default_value()
  >>> pprint(viscous.model.allowed_values(), width=1)
  ['inviscid', 'laminar', 'k-omega', ...]  # plus additional models
  >>> cold_inlet = VelocityInlet(settings_source=solver_session, name="cold-inlet")
  >>> cold_inlet.turb_intensity.min()
  0
  >>> cold_inlet.turb_intensity.max()
  1


Active objects and commands
---------------------------
Objects and commands can be active or inactive, depending on the application
state. A setting is usable only if it and all its ancestors are active.
Nothing beneath an inactive object can be used.

The ``is_active()`` method reports only the object's or command's own status,
so it can return ``True`` when an ancestor is inactive. Use
``is_effectively_active()`` to check the entire hierarchy. It checks the
current Fluent state, including inside a ``BatchOps`` block, and can require
one server call per path level. It does not check whether the object is
read-only. When using a setting immediately, catching ``InactiveObjectError``
avoids repeating these checks.

Activity is checked when you use a setting, not when you reference it. You can
therefore keep a reference to a setting that is not yet usable, and use it once
the application state changes. PyFluent checks the path from the root and
reports the first inactive object:

.. code-block:: python

   model = solver.settings.setup.models.turbulence.model
   read_file = solver.settings.file.read
   read_file(file_type=read_file.file_type.CASE, file_name=case_file_name)
   model.set_state(model.INVISCID)

While a setting or any of its ancestors is inactive:

* Reading or changing its state raises ``InactiveObjectError``. Changes include
  creating, renaming, and deleting named objects.
* Executing a command or query raises ``InactiveObjectError``.
* ``get_active_child_names()`` and metadata queries, such as ``is_read_only()``
  and ``default_value()``, raise ``InactiveObjectError``.
* ``is_active()`` still reports the object's own status.
* If static allowed values are available, ``allowed_values()``,
  ``get_attr("allowed-values")``, and non-recursive
  ``get_attrs(["allowed-values"])`` return them with a warning. They are for
  reference only and can differ from the values valid in the current state.
  Without static values, these calls raise ``InactiveObjectError``.

For paths containing wildcards, PyFluent checks only the objects above the first
wildcard. Therefore, ``is_effectively_active()`` can return ``True`` even if
some matches are inactive. Inside a ``BatchOps`` block, PyFluent leaves checks
on changes and commands to Fluent because an earlier queued operation might
activate the target.

The ``get_active_child_names()`` method returns a list of
active children::

  >>> from ansys.fluent.core.solver import Models
  >>> models = Models(settings_source=solver_session)
  >>> models.get_active_child_names()
  ['energy', 'multiphase', 'viscous']

The ``get_active_command_names()`` method returns the list of active
commands::

  >>> solver_session.settings.solution.run_calculation.get_active_command_names()
  ['iterate']

Wildcards
---------
You can use wildcards when using named objects, list objects, and string list settings.
For named objects and list objects, for instance::

  >>> from ansys.fluent.core.solver import FluidCellZone
  >>> fluid = FluidCellZone(settings_source=solver_session, name="*")
  >>> fluid.sources.terms["*mom*"]()
  {'fluid': {'sources': {'terms': {'x-momentum': [], 'y-momentum': [], 'z-momentum': []}}}}

Also, when you have one or more velocity inlets with "inlet" in their names::

  >>> from ansys.fluent.core.solver import VelocityInlet
  >>> inlet = VelocityInlet(settings_source=solver_session, name="*inlet*")
  >>> inlet.vmag()
  {'velo-inlet_2': {'vmag': {'option': 'value', 'value': 50}},
  'velo-inlet_1': {'vmag': {'option': 'value', 'value': 35}}

Wildcards can also be used in the arguments of commands. For instance, you can
change the type of every cell zone whose name starts with "solid" by passing a
wildcard pattern to the ``zone_list`` argument of the ``set_zone_type`` command::

  >>> from ansys.fluent.core.solver import CellZoneConditions
  >>> cell_zone_conditions = CellZoneConditions(settings_source=solver_session)
  >>> cell_zone_conditions.set_zone_type(zone_list="solid*", new_type=cell_zone_conditions.set_zone_type.new_type.SOLID)

For string lists with allowed values, for instance::

  >>> solver_session.settings.results.graphics.contour['contour-1'].surfaces_list.set_state('in*')

sets ``surfaces_list`` to all matches of surface names starting with ``in``, so when you prompt for the
list of surfaces::

  >>> solver_session.settings.results.graphics.contour['contour-1'].surfaces_list()
  ['in1', 'in2']

The following list summarizes common wildcards:

- ``*`` indicates zero or more occurrences of the preceding element. For example, ``'in*'`` lists
  only items starting with "in" such as in1 and in2, whereas *in* lists only items that have
  the string "in" within the name.

- ``?`` substitutes for a single unknown character. For example, ``'gr?y'`` would list ``grey`` and ``gray``.

- ``[]`` indicates a range of numbers or characters at the beginning of a string. For example,
  ``'[to]'`` would match anything starting with "t" and anything starting with "o" in the name. Using
  ``'[a-z]'`` would match anything starting with a character between "a" and "z" inclusively, or
  using ``'[0-9]'`` would match the initial character with any number between "0" and "9" inclusively.

- ``^`` indicates a Boolean NOT function, or negation. For example, ``'^*in*'`` would list anything
  not containing ``in``.

- ``|`` indicates a Boolean OR function. For example, ``'*part*|*solid*'`` would list anything
  containing either ``part`` or ``solid`` such as ``part2-solid-1``, ``part2-solid-2``, ``part-3``,
  ``solid``, and ``solid-1``.

- ``&`` indicates a Boolean AND function. For example, ``'*part*&*solid*'`` would list anything
  containing both ``part`` and ``solid`` such as ``part2-solid-1`` and ``part2-solid-2``.


.. toctree::
   :maxdepth: 1
   :hidden:

   set_up/setup_contents
   solution
   run_control
