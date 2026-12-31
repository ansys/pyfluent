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

from typing import Any
from unittest.mock import Mock

import numpy as np
import pytest

from ansys.fluent.core import FluentVersion
from ansys.fluent.core._grpc_services.reduction_service import _locn_names_and_objs
from ansys.fluent.core.diagnostics.exceptions import DisallowedValuesError
from ansys.fluent.core.examples import download_file
from ansys.fluent.core.fields.reduction import Reduction, Weight
from ansys.fluent.core.fields.reduction import functional as reduction
from ansys.units import VariableCatalog


def _test_locn_extraction(solver1, solver2):
    solver1_boundary_conditions = solver1.setup.boundary_conditions
    solver2_boundary_conditions = solver2.setup.boundary_conditions
    locns = _locn_names_and_objs(["inlet1"])
    assert locns == [["inlet1", ["inlet1"]]]

    all_bcs = solver1_boundary_conditions
    locns = _locn_names_and_objs(all_bcs)
    fluent_version = solver1.get_fluent_version()
    if fluent_version >= FluentVersion.v261:
        assert locns == [
            ["outlet", all_bcs],
            ["inlet1", all_bcs],
            ["inlet2", all_bcs],
            ["wall", all_bcs],
        ]
    else:
        assert locns == [
            ["interior--fluid", all_bcs],
            ["outlet", all_bcs],
            ["inlet1", all_bcs],
            ["inlet2", all_bcs],
            ["wall", all_bcs],
        ]

    locns = _locn_names_and_objs([all_bcs["inlet1"]])
    assert locns == [["inlet1", all_bcs["inlet1"]]]

    all_bcs = solver1_boundary_conditions
    all_bcs2 = solver2_boundary_conditions
    locns = _locn_names_and_objs([all_bcs, all_bcs2])
    if fluent_version >= FluentVersion.v261:
        assert locns == [
            ["outlet", all_bcs],
            ["inlet1", all_bcs],
            ["inlet2", all_bcs],
            ["wall", all_bcs],
            ["outlet", all_bcs2],
            ["inlet1", all_bcs2],
            ["inlet2", all_bcs2],
            ["wall", all_bcs2],
        ]
    else:
        assert locns == [
            ["interior--fluid", all_bcs],
            ["outlet", all_bcs],
            ["inlet1", all_bcs],
            ["inlet2", all_bcs],
            ["wall", all_bcs],
            ["interior--fluid", all_bcs2],
            ["outlet", all_bcs2],
            ["inlet1", all_bcs2],
            ["inlet2", all_bcs2],
            ["wall", all_bcs2],
        ]


def _test_context(solver):
    solver.solution.initialization.hybrid_initialize()

    assert solver.fields.reduction.area(
        locations=[solver.setup.boundary_conditions.velocity_inlet["inlet1"]],
        ctxt=solver,
    )

    assert solver.fields.reduction.area(locations=["inlet1"], ctxt=solver)


def _test_area_average(solver):
    solver.solution.initialization.hybrid_initialize()
    solver_named_expressions = solver.setup.named_expressions
    solver_named_expressions["test_expr_1"] = {}
    solver_named_expressions["test_expr_1"].definition = (
        "AreaAve(AbsolutePressure, ['inlet1'])"
    )
    expr_val = solver_named_expressions["test_expr_1"].get_value()
    assert isinstance(expr_val, float) and expr_val != 0.0
    val = solver.fields.reduction.area_average(
        expression=VariableCatalog.ABSOLUTE_PRESSURE,
        locations=solver.setup.boundary_conditions.velocity_inlet,
    )
    assert val == expr_val
    solver_named_expressions.pop(key="test_expr_1")


def _test_min(solver1, solver2):
    s1_min = solver1.fields.reduction.minimum(
        expression=VariableCatalog.ABSOLUTE_PRESSURE,
        locations=solver1.setup.boundary_conditions.velocity_inlet,
    )
    s2_min = solver2.fields.reduction.minimum(
        expression=VariableCatalog.ABSOLUTE_PRESSURE,
        locations=solver2.setup.boundary_conditions.velocity_inlet,
    )
    result = reduction.minimum(
        expression=VariableCatalog.ABSOLUTE_PRESSURE,
        locations=solver1.setup.boundary_conditions.velocity_inlet
        + solver2.setup.boundary_conditions.velocity_inlet,
    )
    assert result == min(s1_min, s2_min)


def _test_count(solver):
    solver.solution.initialization.hybrid_initialize()
    solver_named_expressions = solver.setup.named_expressions
    s_velocity_inlet = solver.setup.boundary_conditions.velocity_inlet
    solver_named_expressions["test_expr_1"] = {}
    solver_named_expressions["test_expr_1"].definition = "Count(['inlet1'])"
    expr_val_1 = solver_named_expressions["test_expr_1"].get_value()
    solver_named_expressions["test_expr_1"].definition = "Count(['inlet2'])"
    expr_val_2 = solver_named_expressions["test_expr_1"].get_value()
    solver_named_expressions["test_expr_1"].definition = "Count(['inlet1', 'inlet2'])"
    expr_val_3 = solver_named_expressions["test_expr_1"].get_value()
    assert expr_val_3 == expr_val_1 + expr_val_2
    red_val_1 = solver.fields.reduction.count(locations=[s_velocity_inlet["inlet1"]])
    red_val_2 = solver.fields.reduction.count(locations=[s_velocity_inlet["inlet2"]])
    red_val_3 = solver.fields.reduction.count(locations=s_velocity_inlet)
    assert red_val_1 == expr_val_1
    assert red_val_2 == expr_val_2
    assert red_val_3 == expr_val_3
    solver_named_expressions.pop(key="test_expr_1")


def _test_count_if(solver):
    solver.solution.initialization.hybrid_initialize()
    solver_named_expressions = solver.setup.named_expressions
    s_velocity_inlet = solver.setup.boundary_conditions.velocity_inlet
    solver_named_expressions["test_expr_1"] = {}
    solver_named_expressions["test_expr_1"].definition = (
        "CountIf(AbsolutePressure > 0[Pa], ['inlet1'])"
    )
    expr_val_1 = solver_named_expressions["test_expr_1"].get_value()
    solver_named_expressions["test_expr_1"].definition = (
        "CountIf(AbsolutePressure > 0[Pa], ['inlet2'])"
    )
    expr_val_2 = solver_named_expressions["test_expr_1"].get_value()
    solver_named_expressions["test_expr_1"].definition = (
        "CountIf(AbsolutePressure > 0[Pa], ['inlet1', 'inlet2'])"
    )
    expr_val_3 = solver_named_expressions["test_expr_1"].get_value()
    assert expr_val_3 == expr_val_1 + expr_val_2
    red_val_1 = solver.fields.reduction.count_if(
        condition="AbsolutePressure > 0[Pa]", locations=["inlet1"]
    )
    red_val_2 = solver.fields.reduction.count_if(
        condition="AbsolutePressure > 0[Pa]", locations=[s_velocity_inlet["inlet2"]]
    )
    red_val_3 = solver.fields.reduction.count_if(
        condition="AbsolutePressure > 0[Pa]", locations=s_velocity_inlet
    )
    assert red_val_1 == expr_val_1
    assert red_val_2 == expr_val_2
    assert red_val_3 == expr_val_3
    solver_named_expressions.pop(key="test_expr_1")


def _test_functional_count_if(solver):
    condition = "AbsolutePressure > 0[Pa]"
    inlets = solver.setup.boundary_conditions.velocity_inlet
    assert reduction.count_if(condition, ["inlet1"], ctxt=solver) == pytest.approx(
        solver.fields.reduction.count_if(condition, ["inlet1"])
    )
    assert reduction.count_if(condition, inlets) == pytest.approx(
        solver.fields.reduction.count_if(condition, inlets)
    )
    assert reduction.count_if("AbsolutePressure < 0[Pa]", inlets) == 0


def _test_functional_mass_flow_average_absolute(solver):
    locations = ["inlet1", "outlet"]
    expression = "VelocityMagnitude"
    expected = solver.fields.reduction.mass_flow_average_absolute(expression, locations)
    assert reduction.mass_flow_average_absolute(
        expression, locations, ctxt=solver
    ) == pytest.approx(expected)


def _test_centroid(solver):
    solver.solution.initialization.hybrid_initialize()
    solver_named_expressions = solver.setup.named_expressions
    velocity_inlet = solver.setup.boundary_conditions.velocity_inlet
    solver_named_expressions["test_expr_1"] = {}
    solver_named_expressions["test_expr_1"].definition = "Centroid(['inlet1'])"
    expr_val_1 = solver_named_expressions["test_expr_1"].get_value()
    solver_named_expressions["test_expr_1"].definition = "Centroid(['inlet2'])"
    expr_val_2 = solver_named_expressions["test_expr_1"].get_value()
    solver_named_expressions["test_expr_1"].definition = (
        "Centroid(['inlet1', 'inlet2'])"
    )
    expr_val_3 = solver_named_expressions["test_expr_1"].get_value()
    red_val_1 = solver.fields.reduction.centroid(locations=[velocity_inlet["inlet1"]])
    red_val_2 = solver.fields.reduction.centroid(locations=[velocity_inlet["inlet2"]])
    red_val_3 = solver.fields.reduction.centroid(locations=velocity_inlet)
    assert [red_val_1[0], red_val_1[1], red_val_1[2]] == expr_val_1
    assert [red_val_2[0], red_val_2[1], red_val_2[2]] == expr_val_2
    assert [red_val_3[0], red_val_3[1], red_val_3[2]] == expr_val_3
    solver_named_expressions.pop(key="test_expr_1")


def _test_area_integrated_average(solver1, solver2):
    solver1.solution.initialization.hybrid_initialize()
    solver2.solution.initialization.hybrid_initialize()
    solver1_boundary_conditions = solver1.setup.boundary_conditions
    solver2_boundary_conditions = solver2.setup.boundary_conditions
    solver1_named_expr = solver1.setup.named_expressions
    solver2_named_expr = solver2.setup.named_expressions

    solver1_named_expr["test_expr_1"] = {}
    solver1_named_expr["test_expr_1"].definition = (
        "AreaInt(AbsolutePressure, ['inlet1'])"
    )
    expr_val_1 = solver1_named_expr["test_expr_1"].get_value()

    solver1_named_expr["test_expr_1"].definition = (
        "AreaInt(AbsolutePressure, ['inlet2'])"
    )
    expr_val_2 = solver1_named_expr["test_expr_1"].get_value()
    solver1_named_expr["test_expr_1"].definition = (
        "AreaInt(AbsolutePressure, ['inlet1', 'inlet2'])"
    )
    expr_val_3 = solver1_named_expr["test_expr_1"].get_value()

    assert expr_val_3 - (expr_val_1 + expr_val_2) <= 0.000000001

    red_val_1 = solver1.fields.reduction.area_integral(
        expression=VariableCatalog.ABSOLUTE_PRESSURE,
        locations=[solver1_boundary_conditions.velocity_inlet["inlet1"]],
    )
    red_val_2 = solver1.fields.reduction.area_integral(
        expression=VariableCatalog.ABSOLUTE_PRESSURE,
        locations=[solver1_boundary_conditions.velocity_inlet["inlet2"]],
    )
    red_val_3 = solver1.fields.reduction.area_integral(
        expression=VariableCatalog.ABSOLUTE_PRESSURE,
        locations=solver1_boundary_conditions.velocity_inlet,
    )

    assert red_val_1 == expr_val_1
    assert red_val_2 == expr_val_2
    assert red_val_3 == expr_val_3

    solver2_named_expr["test_expr_1"] = {}
    solver2_named_expr["test_expr_1"].definition = (
        "AreaInt(AbsolutePressure, ['inlet1'])"
    )
    expr_val_4 = solver2_named_expr["test_expr_1"].get_value()

    solver2_named_expr["test_expr_1"].definition = (
        "AreaInt(AbsolutePressure, ['inlet2'])"
    )
    expr_val_5 = solver2_named_expr["test_expr_1"].get_value()
    solver2_named_expr["test_expr_1"].definition = (
        "AreaInt(AbsolutePressure, ['inlet1', 'inlet2'])"
    )
    expr_val_6 = solver2_named_expr["test_expr_1"].get_value()

    assert expr_val_6 - (expr_val_4 + expr_val_5) <= 0.000000001

    red_val_4 = solver2.fields.reduction.area_integral(
        expression=VariableCatalog.ABSOLUTE_PRESSURE,
        locations=[solver2_boundary_conditions.velocity_inlet["inlet1"]],
    )
    red_val_5 = solver2.fields.reduction.area_integral(
        expression=VariableCatalog.ABSOLUTE_PRESSURE,
        locations=[solver2_boundary_conditions.velocity_inlet["inlet2"]],
    )
    red_val_6 = solver2.fields.reduction.area_integral(
        expression=VariableCatalog.ABSOLUTE_PRESSURE,
        locations=solver2_boundary_conditions.velocity_inlet,
    )

    assert red_val_4 == expr_val_4
    assert red_val_5 == expr_val_5
    assert red_val_6 == expr_val_6

    red_val_7 = solver2.fields.reduction.area_integral(
        expression=VariableCatalog.ABSOLUTE_PRESSURE,
        locations=solver1_boundary_conditions.velocity_inlet
        + solver2_boundary_conditions.velocity_inlet,
    )

    assert red_val_7 - (expr_val_3 + expr_val_6) <= 0.000000001

    solver1_named_expr.pop(key="test_expr_1")


def _test_error_handling(solver):
    if int(solver._version) < 241:
        with pytest.raises(RuntimeError):
            solver.fields.reduction.area_average(
                expression="AbsoluteVelocity",  # This is a wrong expression intentionally passed
                locations=solver.setup.boundary_conditions.velocity_inlet,
            )


def _test_force(solver):
    solver.solution.initialization.hybrid_initialize()
    solver_named_expressions = solver.setup.named_expressions
    solver_named_expressions["test_expr_1"] = {}
    solver_named_expressions["test_expr_1"].definition = "Force(['wall'])"
    expr_val_1 = solver_named_expressions["test_expr_1"].get_value()

    red_total_force = solver.fields.reduction.force(
        locations=solver.setup.boundary_conditions.wall
    )
    red_pressure_force = solver.fields.reduction.pressure_force(
        locations=solver.setup.boundary_conditions.wall
    )
    red_viscous_force = solver.fields.reduction.viscous_force(
        locations=solver.setup.boundary_conditions.wall
    )

    assert [red_total_force[0], red_total_force[1], red_total_force[2]] == expr_val_1

    assert red_pressure_force[0] + red_viscous_force[0] == red_total_force[0]

    assert red_pressure_force[1] + red_viscous_force[1] == red_total_force[1]

    assert red_pressure_force[2] + red_viscous_force[2] == red_total_force[2]

    solver_named_expressions.pop(key="test_expr_1")


def _test_moment(solver):
    solver.solution.initialization.hybrid_initialize()
    solver_named_expressions = solver.setup.named_expressions
    location = solver.setup.boundary_conditions.wall
    solver_named_expressions["test_expr_1"] = {}
    solver_named_expressions["test_expr_1"].definition = (
        "Moment(Force(['wall']),['wall'])"
    )
    expr_val_1 = solver_named_expressions["test_expr_1"].get_value()

    solver_named_expressions["test_expr_1"].definition = "Moment(['inlet1'],['wall'])"
    expr_val_2 = solver_named_expressions["test_expr_1"].get_value()

    red_moment_force = solver.fields.reduction.moment(
        expression="Force(['wall'])", locations=location
    )

    red_moment_location = solver.fields.reduction.moment(
        expression="['inlet1']", locations=location
    )

    assert [red_moment_force[0], red_moment_force[1], red_moment_force[2]] == expr_val_1
    assert [
        red_moment_location[0],
        red_moment_location[1],
        red_moment_location[2],
    ] == expr_val_2

    solver_named_expressions.pop(key="test_expr_1")


def _test_sum(solver):
    solver.solution.initialization.hybrid_initialize()
    solver.setup.named_expressions["test_expr_1"] = {}
    solver.setup.named_expressions["test_expr_1"].definition.set_state(
        ("Sum(AbsolutePressure, ['inlet1'], Weight=Area)")
    )
    expr_val = solver.setup.named_expressions["test_expr_1"].get_value()
    assert isinstance(expr_val, float) and expr_val != 0.0

    val = solver.fields.reduction.sum(
        expression=VariableCatalog.ABSOLUTE_PRESSURE,
        locations=[solver.setup.boundary_conditions.velocity_inlet["inlet1"]],
        weight="Area",
    )

    assert val == expr_val
    solver.setup.named_expressions.pop(key="test_expr_1")


def _test_sum_if(solver):
    solver.solution.initialization.hybrid_initialize()
    solver.setup.named_expressions["test_expr_1"] = {}
    solver.setup.named_expressions["test_expr_1"].definition.set_state(
        ("SumIf(AbsolutePressure, AbsolutePressure > 0[Pa], ['inlet1'], Weight=Area)")
    )
    expr_val = solver.setup.named_expressions["test_expr_1"].get_value()
    assert isinstance(expr_val, float) and expr_val != 0.0

    val = solver.fields.reduction.sum_if(
        expression=VariableCatalog.ABSOLUTE_PRESSURE,
        condition="AbsolutePressure > 0[Pa]",
        locations=[solver.setup.boundary_conditions.velocity_inlet["inlet1"]],
        weight=Weight.AREA,
    )

    assert val == expr_val
    solver.setup.named_expressions.pop(key="test_expr_1")


def _test_centroid_2_sources(solver1, solver2):
    s1_cent = solver1.fields.reduction.centroid(
        locations=solver1.setup.boundary_conditions.velocity_inlet
    )
    s2_cent = solver2.fields.reduction.centroid(
        locations=solver2.setup.boundary_conditions.velocity_inlet
    )

    result = reduction.centroid(
        locations=solver1.setup.boundary_conditions.velocity_inlet
        + solver2.setup.boundary_conditions.velocity_inlet
    )
    assert [round(x, 5) for x in result] == [
        (round(x, 5) + round(y, 5)) / 2 for x, y in zip(*[s1_cent, s2_cent])
    ]


@pytest.fixture
def static_mixer_case_session2(static_mixer_case_session: Any):
    return static_mixer_case_session


def test_functional_reduction_import_compatibility(monkeypatch):
    from ansys.fluent.core.solver.function import reduction as legacy

    assert legacy.Weight is Weight
    assert all(
        getattr(legacy, name) is getattr(reduction, name) for name in legacy.__all__
    )
    solver1 = object()
    solver2 = object()
    monkeypatch.setattr(
        reduction,
        "_locns",
        lambda locations, ctxt: [(solver1, ["a"]), (solver2, ["b"])],
    )
    values = iter([10.0, 2.0, 20.0, 3.0])
    monkeypatch.setattr(
        reduction, "_eval_reduction", lambda *args, **kwargs: next(values)
    )

    assert reduction.area_average("Pressure", ["a", "b"]) == 16.0


@pytest.mark.parametrize("limit", [reduction.minimum, reduction.maximum])
def test_functional_limit_without_locations(limit):
    # An empty tuple resolves to no location; it used to return None silently.
    with pytest.raises(RuntimeError, match=r"^No locations specified\.$"):
        limit("Pressure", ())


@pytest.mark.parametrize(
    "method_name,args",
    [("area", ()), ("area_average", ("AbsolutePressure",)), ("centroid", ())],
)
@pytest.mark.parametrize("ctxt", [None, object()], ids=["implicit", "explicit"])
def test_reduction_empty_locations(method_name, args, ctxt):
    service = Mock()
    client = Reduction(service)

    with pytest.raises(ValueError, match=r"^No locations specified\.$"):
        getattr(client, method_name)(*args, locations=[], ctxt=ctxt)

    assert not service.mock_calls


@pytest.mark.parametrize(
    "method_name,args",
    [("area", ()), ("area_average", ("AbsolutePressure",)), ("centroid", ())],
)
@pytest.mark.parametrize("ctxt", [None, object()], ids=["implicit", "explicit"])
@pytest.mark.parametrize(
    "locations",
    [["inlet1"], ("inlet1",), np.array(["inlet1"])],
    ids=["list", "tuple", "array"],
)
def test_reduction_nonempty_locations(method_name, args, ctxt, locations):
    service = Mock()
    result = object()
    getattr(service, method_name).return_value = result
    client = Reduction(service)

    assert getattr(client, method_name)(*args, locations=locations, ctxt=ctxt) is result
    getattr(service, method_name).assert_called_once_with(*args, locations, ctxt)


def test_reductions(
    static_mixer_case_session: Any, static_mixer_case_session2: Any
) -> None:
    solver1 = static_mixer_case_session
    solver2 = static_mixer_case_session2
    _test_context(solver1)
    _test_locn_extraction(solver1, solver2)
    _test_area_average(solver1)
    _test_count(solver1)
    _test_count_if(solver1)
    _test_functional_count_if(solver1)
    _test_functional_mass_flow_average_absolute(solver1)
    _test_centroid(solver1)
    _test_area_integrated_average(solver1, solver2)
    _test_error_handling(solver1)
    _test_force(solver1)
    _test_moment(solver1)
    _test_sum(solver1)
    _test_sum_if(solver1)
    # The case and data are changed after this point to check the functional reduction with multiple solvers
    case_path = download_file(
        file_name="exhaust_system.cas.h5", directory="pyfluent/exhaust_system"
    )
    download_file(
        file_name="exhaust_system.dat.h5", directory="pyfluent/exhaust_system"
    )
    solver1.file.read_case_data(file_name=case_path)
    case_path1 = download_file("elbow1.cas.h5", "pyfluent/file_session")
    download_file("elbow1.dat.h5", "pyfluent/file_session")
    solver2.file.read_case_data(file_name=case_path1)
    _test_min(solver1, solver2)
    _test_centroid_2_sources(solver1, solver2)


def test_functional_conditional_and_absolute_reductions_multiple_solvers(
    static_mixer_case_session, new_solver_session_t4
):
    solver1 = static_mixer_case_session
    solver2 = new_solver_session_t4
    case_name = download_file("Static_Mixer_main.cas.h5", "pyfluent/static_mixer")
    solver2.file.read(file_type="case", file_name=case_name)
    solver1.solution.initialization.hybrid_initialize()
    solver2.solution.initialization.hybrid_initialize()

    inlet = solver1.setup.boundary_conditions.velocity_inlet["inlet1"]
    outlet = solver2.setup.boundary_conditions.pressure_outlet["outlet"]
    condition = "AbsolutePressure > 0[Pa]"
    counts = [
        solver1.fields.reduction.count_if(condition, ["inlet1"]),
        solver2.fields.reduction.count_if(condition, ["outlet"]),
    ]
    assert reduction.count_if(condition, [inlet, outlet]) == pytest.approx(
        counts[0] + counts[1]
    )

    expression = "VelocityMagnitude"
    averages = [
        solver1.fields.reduction.mass_flow_average_absolute(expression, ["inlet1"]),
        solver2.fields.reduction.mass_flow_average_absolute(expression, ["outlet"]),
    ]
    weights = []
    for solver, location in ((solver1, "inlet1"), (solver2, "outlet")):
        expressions = solver.setup.named_expressions
        expressions["test_expr_1"] = {}
        expressions["test_expr_1"].definition = (
            f"MassFlowAveAbs(VelocityMagnitude, ['{location}'])"
        )
        weights.append(expressions["test_expr_1"].get_value())
        expressions.pop(key="test_expr_1")
    assert sum(weights) > 0
    expected = sum(a * w for a, w in zip(averages, weights)) / sum(weights)
    assert reduction.mass_flow_average_absolute(
        expression, [inlet, outlet]
    ) == pytest.approx(expected)


def test_reduction_does_not_modify_case(static_mixer_case_session: Any):
    solver = static_mixer_case_session
    solver.solution.initialization.hybrid_initialize()
    # After reading the static-mixer case in Fluent, case-modified? flag is somehow True
    solver.scheme.eval("(%save-case-id)")
    assert not solver.scheme.eval("(case-modified?)")
    solver.reduction.area_average(
        expression="AbsolutePressure",
        locations=solver.setup.boundary_conditions.velocity_inlet,
    )
    assert not solver.scheme.eval("(case-modified?)")


def test_fix_for_invalid_location_inputs(static_mixer_case_session: Any):
    solver = static_mixer_case_session
    solver.solution.initialization.hybrid_initialize()

    assert solver.fields.reduction.area(locations=["inlet1"], ctxt=solver)

    with pytest.raises(ValueError):
        assert solver.fields.reduction.area(locations=["inlet-1"], ctxt=solver)

    with pytest.raises(KeyError):
        assert solver.fields.reduction.area(
            locations=[solver.setup.boundary_conditions.velocity_inlet["inlet-1"]]
        )

    assert solver.fields.reduction.area(locations=["inlet1"])

    with pytest.raises(ValueError):
        assert solver.fields.reduction.area(locations=["inlet-1"])

    with pytest.raises(DisallowedValuesError):
        solver.fields.reduction.area(
            locations=[solver.setup.boundary_conditions.velocity_inlet]
        )

    with pytest.raises(DisallowedValuesError):
        reduction.minimum(
            expression="AbsolutePressure",
            locations=[
                solver.setup.boundary_conditions.velocity_inlet,
                solver.setup.boundary_conditions.velocity_inlet,
            ],
        )


@pytest.mark.fluent_version(">=25.2")
def test_fix_for_empty_location_inputs(static_mixer_case_session: Any):
    solver = static_mixer_case_session
    solver.solution.initialization.hybrid_initialize()

    assert solver.fields.reduction.area(locations=["inlet1"])

    with pytest.raises(RuntimeError, match=r"^No locations specified\.$"):
        assert reduction.area(locations=[], ctxt=solver)

    with pytest.raises(RuntimeError, match=r"^No locations specified\.$"):
        assert reduction.area_average(
            expression="AbsolutePressure", locations=[], ctxt=solver
        )

    with pytest.raises(RuntimeError, match=r"^No locations specified\.$"):
        assert reduction.centroid(locations=[], ctxt=solver)

    with pytest.raises(ValueError, match=r"^No locations specified\.$"):
        assert solver.fields.reduction.area(locations=[])

    with pytest.raises(ValueError, match=r"^No locations specified\.$"):
        assert solver.fields.reduction.area_average(
            expression="AbsolutePressure", locations=[]
        )

    with pytest.raises(ValueError, match=r"^No locations specified\.$"):
        assert solver.fields.reduction.centroid(locations=[])


@pytest.mark.fluent_version(">=25.1")
def test_named_expression_as_input(static_mixer_case_session):
    solver = static_mixer_case_session
    solver.solution.initialization.hybrid_initialize()
    solver_named_expressions = solver.setup.named_expressions

    # Area average
    area_average_expression = solver_named_expressions.create()
    area_average_expression.definition = "AreaAve(AbsolutePressure, ['inlet1'])"
    expr_val = area_average_expression.get_value()
    assert isinstance(expr_val, float) and expr_val != 0.0

    absolute_pressure_expression = solver_named_expressions.create()
    absolute_pressure_expression.definition = "AbsolutePressure"

    val = solver.fields.reduction.area_average(
        expression=absolute_pressure_expression,
        locations=solver.setup.boundary_conditions.velocity_inlet,
    )
    assert val == expr_val

    # Sum if
    sum_if_expression = solver_named_expressions.create()
    sum_if_expression.definition = (
        "SumIf(AbsolutePressure, AbsolutePressure > 0[Pa], ['inlet1'], Weight=Area)"
    )
    expr_val = sum_if_expression.get_value()
    assert isinstance(expr_val, float) and expr_val != 0.0

    val = solver.fields.reduction.sum_if(
        expression=absolute_pressure_expression,
        condition="AbsolutePressure > 0[Pa]",
        locations=[solver.setup.boundary_conditions.velocity_inlet["inlet1"]],
        weight=Weight.AREA,
    )
    assert val == expr_val


@pytest.mark.fluent_version(">=25.1")
def test_named_expression_as_input_for_multiple_solvers(
    static_mixer_case_session: Any, static_mixer_case_session2: Any
):
    solver1 = static_mixer_case_session
    solver2 = static_mixer_case_session2
    solver1.solution.initialization.hybrid_initialize()
    solver2.solution.initialization.hybrid_initialize()

    solver_named_expressions = solver1.setup.named_expressions

    absolute_pressure_expression = solver_named_expressions.create()
    absolute_pressure_expression.definition = "AbsolutePressure"

    s1_min = solver1.fields.reduction.minimum(
        expression=absolute_pressure_expression,
        locations=solver1.setup.boundary_conditions.velocity_inlet,
    )
    s2_min = solver2.fields.reduction.minimum(
        expression=absolute_pressure_expression,
        locations=solver2.setup.boundary_conditions.velocity_inlet,
    )
    result = reduction.minimum(
        expression=absolute_pressure_expression,
        locations=solver1.setup.boundary_conditions.velocity_inlet
        + solver2.setup.boundary_conditions.velocity_inlet,
    )
    assert result == min(s1_min, s2_min)
