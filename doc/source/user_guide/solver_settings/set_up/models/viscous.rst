Viscous model
=============

Setting up and querying the model
---------------------------------

.. code:: python

    >>> from ansys.fluent.core.solver import Viscous
    >>> viscous = Viscous(settings_source=solver_session)
    >>> from pprint import pprint
    >>> pprint(viscous.get_state(), width=1)
    {'k_omega_model': 'sst',
     'k_omega_options': {'kw_low_re_correction': False},
     'model': 'k-omega',
     'near_wall_treatment': {'wall_omega_treatment': 'correlation'},
     'options': {'corner_flow_correction': False,
                 'curvature_correction': False,
                 'production_kato_launder_enabled': False,
                 'production_limiter': {'clip_factor': 10.0,
                                        'enabled': True},
                 'viscous_heating': False},
     'transition_module': 'none',
     'turbulence_expert': {'restore_sst_v61': False,
                           'thermal_p_function': True,
                           'turb_non_newtonian': False},
     'user_defined': {'energy_prandtl': 'none',
                      'turb_visc_func': 'none',
                      'wall_prandtl': 'none'}}
    >>> viscous.model.allowed_values()
    ['inviscid', 'laminar', 'k-omega', ...]  # plus additional models
    >>> viscous.options.corner_flow_correction.is_active()
    True
    >>> viscous.model.set_state(viscous.model.K_EPSILON)
    >>> viscous.options.corner_flow_correction.is_active()
    False
    >>> viscous.k_epsilon_model.get_state()
    'standard'
    >>> viscous.k_omega_model.is_active()
    False
    >>> viscous.k_epsilon_model.allowed_values()
    ['standard',
     'realizable',
     'rng']
    >>> viscous.options.production_kato_launder_enabled.is_active()
    True
    >>> viscous.options.production_kato_launder_enabled.get_state()
    False
    >>> viscous.k_epsilon_model.set_state(viscous.k_epsilon_model.REALIZABLE)
    >>> viscous.options.production_kato_launder_enabled.is_active()
    False
