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

"""Module providing reductions functions that can be applied to Fluent data from one or
across multiple remote Fluent sessions.

The following parameters are relevant for the reduction functions. The
expr parameter is not relevant to all reductions functions.

Parameters
----------
expression : str | VariableDescriptor | Group
    Expression that can be either a string, a ``VariableCatalog``
    entry (for example, ``VariableCatalog.ABSOLUTE_PRESSURE``) or an
    instance of a specific settings API named_expressions
    object. The expression can be a field variable or a
    a valid Fluent expression. A specified named expression
    can be handled for multiple solvers as long as the
    expression's definition is valid in each solver (it
    does not need to be created in each solver)
locations : Iterable[str] | Iterable[SettingsBase]
    A list of location strings, or an API object that can be
    resolved to a list of location strings
    (for example, setup.boundary_conditions,
    or results.surfaces.plane_surface),
    or a list of such objects. If location strings are
    included in the list, then only string must be included
ctxt : Solver | SettingsBase, optional
    An optional solver session, or any settings API object
    that belongs to it, to set the context of the call's
    execution. If the location objects are strings, then
    such a context is required

Returns
-------
float or numpy.ndarray
    The result of the reduction. Expressions that evaluate to a vector
    return an array.

Examples
--------

>>> from ansys.fluent.core.fields.reduction import functional as reduction
>>> # Compute the area average of absolute pressure across all boundary
>>> # condition surfaces of the given solver
>>> reduction.area_average(
...     expr = "AbsolutePressure",
...     locations = solver.settings.setup.boundary_conditions.velocity_inlet
... )
10623.0

>>> from ansys.fluent.core.fields.reduction import functional as reduction
>>> # Compute the minimum of the square of velocity magnitude
>>> # for all pressure outlets across two solvers
>>> named_exprs = solver1.settings.setup.named_expressions
>>> vsquared = named_exprs["vsquared"] = {}
>>> vsquared.definition = "VelocityMagnitude ** 2"
>>> reduction.minimum(
...     expr = vsquared,
...     locations = solver1.settings.setup.boundary_conditions.pressure_outlet
...     + solver2.settings.setup.boundary_conditions.pressure_outlet
...     )
19.28151
"""

from collections.abc import Iterable
from enum import Enum
from typing import TYPE_CHECKING

import numpy as np
from numpy import array
import numpy.typing as npt

from ansys.fluent.core._type_checking import no_runtime_type_check
from ansys.fluent.core._variable_strategies import (
    FluentExprNamingStrategy as naming_strategy,
)
from ansys.fluent.core.diagnostics.exceptions import (
    BadReductionRequest,
    DisallowedValuesError,
)
from ansys.units import VariableDescriptor

# Imported only for type checking (a runtime import of ``Solver`` is circular), so
# every function using these hints is marked with ``@no_runtime_type_check``.
if TYPE_CHECKING:
    from ansys.fluent.core._tools.settings.state_types import DictStateType
    from ansys.fluent.core.solver.flobject import Group, SettingsBase
    from ansys.fluent.core.solver.session.solver import Solver


class Weight(Enum):
    """Enum of available weighting options for ``sum`` and ``sum_if``."""

    AREA = "Area"
    VOLUME = "Volume"
    MASS = "Mass"
    MASS_FLOW_RATE = "MassFlowRate"
    ABS_MASS_FLOW_RATE = "AbsMassFlowRate"

    def __str__(self) -> str:
        return self.value


def _is_iterable(obj):
    return hasattr(type(obj), "__iter__")


def _expand_locn_container(locns):
    try:
        return [[locn, locns] for locn in locns]
    except TypeError as ex:
        raise BadReductionRequest(ex)


def _locn_name_and_obj(locn, locns):
    if isinstance(locn, str):
        return [locn, locns]
    # should call locn_get_name()
    if _is_iterable(locn):
        return _locn_names_and_objs(locn)
    else:
        return [locn.obj_name, locn]


def _locn_names_and_objs(locns):
    if _is_iterable(locns):
        names_and_objs = []
        if locns.__class__.__name__ == "CombinedNamedObject":
            return locns.items()

        for locn in locns:
            if isinstance(locn, Iterable) and not isinstance(locn, (str, bytes)):
                raise DisallowedValuesError("location", locn, list(locn))
            name_and_obj = _locn_name_and_obj(locn, locns)
            if _is_iterable(name_and_obj):
                if isinstance(name_and_obj[0], str):
                    names_and_objs.append(name_and_obj)
                else:
                    names_and_objs.extend(name_and_obj)
        return names_and_objs
    else:
        return _expand_locn_container(locns)


def _root(obj):
    return (
        None
        if isinstance(obj, list)
        else obj if not getattr(obj, "obj_name", None) else _root(obj._parent)
    )


def _validate_locn_list(locn_list, ctxt):
    if not all(locn[0] for locn in locn_list) and (
        any(locn[0] for locn in locn_list) or not ctxt
    ):
        raise BadReductionRequest("Invalid combination of arguments")


def _locns(locns, ctxt):
    if locns == []:
        # Raising 'RuntimeError' instead of 'ValueError' to address a limitation in the server-side implementation.
        raise RuntimeError("No locations specified.")
    locn_names_and_objs = _locn_names_and_objs(locns)
    locn_list = []
    for name, obj in locn_names_and_objs:
        root = _root(obj)
        found = False
        for locn in locn_list:
            if locn[0] is root:
                locn[1].append(name)
                found = True
                break
        if not found:
            locn_list.append([root, [name]])
    _validate_locn_list(locn_list, ctxt)
    return locn_list


def _eval_expr(solver, expr_str):
    named_exprs = solver.setup.named_expressions
    expr_name = "temp_expr_1"
    named_exprs[expr_name] = {}
    # request feature: anonymous name object creation
    expr_obj = named_exprs["temp_expr_1"]
    expr_obj.definition = expr_str
    val = expr_obj.get_value()
    named_exprs.pop(expr_name)
    return val


def _expr_to_expr_str(expr):
    return getattr(expr, "definition", expr) if expr is not None else expr


def _eval_reduction(
    solver, reduction, locations, expr=None, weight=None, condition=None
):
    if weight:
        weight = "Weight=" + str(weight)
        locations = str(locations) + ", " + weight

    if hasattr(expr, "definition"):
        expr = expr.definition()
    expr_str = _expr_to_expr_str(naming_strategy().to_string(expr))
    if condition:
        expr_str = expr_str + ", " + condition
    return _eval_expr(
        solver,
        (
            f"{reduction}({locations})"
            if expr_str is None
            else f"{reduction}({expr_str},{locations})"
        ),
    )


def _extent_expression(
    f_string, extent_name, expr, locations, ctxt, weight=None, condition=None
):
    locns = _locns(locations, ctxt)
    numerator = 0.0
    denominator = 0.0
    for solver, names in locns:
        solver = solver or _root(ctxt)
        val = _eval_reduction(
            solver, f_string, names, expr, weight=weight, condition=condition
        )
        extent = (
            _eval_reduction(
                solver, extent_name, names, expr, weight=weight, condition=condition
            )
            if len(locns) > 1
            else 1
        )
        try:
            numerator += val * extent
            denominator += extent
        except TypeError:
            if isinstance(val, list):
                numerator += np.multiply(val, extent)
                denominator += extent
            else:
                raise RuntimeError(val)
    if denominator == 0.0:
        raise BadReductionRequest("Zero extent computed for average")
    return numerator / denominator


@no_runtime_type_check
def _extent_moment_vector(
    f_string: str,
    expr: "str | VariableDescriptor | Group",
    locations: "Iterable[str] | Iterable[SettingsBase[DictStateType]]",
    ctxt: "Solver | SettingsBase[DictStateType] | None",
) -> tuple[np.float64, ...]:
    locns = _locns(locations, ctxt)
    total = array([0.0, 0.0, 0.0])
    for solver, names in locns:
        solver = solver or _root(ctxt)
        extent = _eval_reduction(solver, f_string, names, expr)
        try:
            total += array(extent)
        except TypeError:
            raise RuntimeError(extent)
    return tuple(total)


def _extent_average(extent_name, expr, locations, ctxt):
    return _extent_expression(f"{extent_name}Ave", extent_name, expr, locations, ctxt)


def _extent_integrated_average(extent_name, expr, locations, ctxt):
    return _extent_expression(f"{extent_name}Int", extent_name, expr, locations, ctxt)


def _extent(extent_name, locations, ctxt, expression=None):
    locns = _locns(locations, ctxt)
    total = 0.0
    for solver, names in locns:
        solver = solver or _root(ctxt)
        extent = (
            _eval_expr(solver, f"{extent_name}({names})")
            if expression is None
            else _eval_reduction(solver, extent_name, names, expression)
        )
        try:
            total += extent
        except TypeError:
            raise RuntimeError(extent)
    return total


def _extent_vectors(extent_name, locations, ctxt) -> tuple[np.float64, ...]:
    locns = _locns(locations, ctxt)
    total = array([0.0, 0.0, 0.0])
    for solver, names in locns:
        solver = solver or _root(ctxt)
        extent = _eval_expr(solver, f"{extent_name}({names})")
        try:
            total += array(extent)
        except TypeError:
            raise RuntimeError(extent)
    return tuple(total)


def _limit(limit, expr, locations, ctxt) -> float:
    locns = _locns(locations, ctxt)
    limit_val = None
    for solver, names in locns:
        solver = solver or _root(ctxt)
        val = _eval_reduction(
            solver, "Minimum" if limit is min else "Maximum", names, expr
        )
        limit_val = val if limit_val is None else limit(val, limit_val)
    if limit_val is None:
        # An empty tuple resolves to no location (an empty list is rejected earlier).
        raise RuntimeError("No locations specified.")
    return limit_val


# Weight for sum
weight = Weight


@no_runtime_type_check
def area_average(
    expression: "str | VariableDescriptor | Group",
    locations: "Iterable[str] | Iterable[SettingsBase[DictStateType]]",
    ctxt: "Solver | SettingsBase[DictStateType] | None" = None,
) -> float | npt.NDArray[np.float64]:
    """Compute the area averaged value of the specified expression over the specified
    locations.

    Parameters
    ----------
    expression : str | VariableDescriptor | Group
    locations : Iterable[str] | Iterable[SettingsBase]
    ctxt : Solver | SettingsBase, optional
    Returns
    -------
    float or numpy.ndarray
    """
    return _extent_average("Area", expression, locations, ctxt)


@no_runtime_type_check
def area_integral(
    expression: "str | VariableDescriptor | Group",
    locations: "Iterable[str] | Iterable[SettingsBase[DictStateType]]",
    ctxt: "Solver | SettingsBase[DictStateType] | None" = None,
) -> float | npt.NDArray[np.float64]:
    """Compute the area integrated averaged of the specified expression over the
    specified locations.

    Parameters
    ----------
    expression : str | VariableDescriptor | Group
    locations : Iterable[str] | Iterable[SettingsBase]
    ctxt : Solver | SettingsBase, optional
    Returns
    -------
    float or numpy.ndarray
    """
    return _extent_integrated_average("Area", expression, locations, ctxt)


@no_runtime_type_check
def volume_average(
    expression: "str | VariableDescriptor | Group",
    locations: "Iterable[str] | Iterable[SettingsBase[DictStateType]]",
    ctxt: "Solver | SettingsBase[DictStateType] | None" = None,
) -> float | npt.NDArray[np.float64]:
    """Compute the volume-weighted average value of the specified expression over the
    specified locations.

    Parameters
    ----------
    expression : str | VariableDescriptor | Group
    locations : Iterable[str] | Iterable[SettingsBase]
    ctxt : Solver | SettingsBase, optional
    Returns
    -------
    float or numpy.ndarray
    """
    return _extent_average("Volume", expression, locations, ctxt)


@no_runtime_type_check
def volume_integral(
    expression: "str | VariableDescriptor | Group",
    locations: "Iterable[str] | Iterable[SettingsBase[DictStateType]]",
    ctxt: "Solver | SettingsBase[DictStateType] | None" = None,
) -> float | npt.NDArray[np.float64]:
    """Compute the volume-weighted total of the specified expression over the specified
    locations.

    Parameters
    ----------
    expression : str | VariableDescriptor | Group
    locations : Iterable[str] | Iterable[SettingsBase]
    ctxt : Solver | SettingsBase, optional
    Returns
    -------
    float or numpy.ndarray
    """
    return _extent_integrated_average("Volume", expression, locations, ctxt)


@no_runtime_type_check
def area(
    locations: "Iterable[str] | Iterable[SettingsBase[DictStateType]]",
    ctxt: "Solver | SettingsBase[DictStateType] | None" = None,
) -> float:
    """Compute the total area of the specified locations.

    Parameters
    ----------
    locations : Iterable[str] | Iterable[SettingsBase]
    ctxt : Solver | SettingsBase, optional
    Returns
    -------
    float
    """
    return _extent("Area", locations, ctxt)


@no_runtime_type_check
def volume(
    locations: "Iterable[str] | Iterable[SettingsBase[DictStateType]]",
    ctxt: "Solver | SettingsBase[DictStateType] | None" = None,
) -> float:
    """Compute the total volume of the specified locations.

    Parameters
    ----------
    locations : Iterable[str] | Iterable[SettingsBase]
    ctxt : Solver | SettingsBase, optional
    Returns
    -------
    float
    """
    return _extent("Volume", locations, ctxt)


@no_runtime_type_check
def count(
    locations: "Iterable[str] | Iterable[SettingsBase[DictStateType]]",
    ctxt: "Solver | SettingsBase[DictStateType] | None" = None,
) -> float:
    """Compute the total number of cells included in the specified locations.

    Parameters
    ----------
    locations : Iterable[str] | Iterable[SettingsBase]
    ctxt : Solver | SettingsBase, optional
    Returns
    -------
    float
    """
    return _extent("Count", locations, ctxt)


@no_runtime_type_check
def count_if(
    condition: str,
    locations: "Iterable[str] | Iterable[SettingsBase[DictStateType]]",
    ctxt: "Solver | SettingsBase[DictStateType] | None" = None,
) -> float:
    """Count faces or cells satisfying the specified condition.

    Parameters
    ----------
    condition : str
    locations : Iterable[str] | Iterable[SettingsBase]
    ctxt : Solver | SettingsBase, optional
    Returns
    -------
    float
    """
    return _extent("CountIf", locations, ctxt, expression=condition)


@no_runtime_type_check
def centroid(
    locations: "Iterable[str] | Iterable[SettingsBase[DictStateType]]",
    ctxt: "Solver | SettingsBase[DictStateType] | None" = None,
) -> tuple[np.float64, ...]:
    """Compute the geometric centroid of the specified location(s) as a vector.

    Parameters
    ----------
    locations : Iterable[str] | Iterable[SettingsBase]
    ctxt : Solver | SettingsBase, optional
    Returns
    -------
    tuple of numpy.float64
    """
    return _extent_vectors("Centroid", locations, ctxt)


@no_runtime_type_check
def force(
    locations: "Iterable[str] | Iterable[SettingsBase[DictStateType]]",
    ctxt: "Solver | SettingsBase[DictStateType] | None" = None,
) -> tuple[np.float64, ...]:
    """Compute the force acting on the location(s) specified (should be walls) as a
    vector.

    Parameters
    ----------
    locations : Iterable[str] | Iterable[SettingsBase]
    ctxt : Solver | SettingsBase, optional
    Returns
    -------
    tuple of numpy.float64
    """
    return _extent_vectors("Force", locations, ctxt)


@no_runtime_type_check
def pressure_force(
    locations: "Iterable[str] | Iterable[SettingsBase[DictStateType]]",
    ctxt: "Solver | SettingsBase[DictStateType] | None" = None,
) -> tuple[np.float64, ...]:
    """Compute the pressure force acting on the location(s) specified (should be walls)
    as a vector.

    Parameters
    ----------
    locations : Iterable[str] | Iterable[SettingsBase]
    ctxt : Solver | SettingsBase, optional
    Returns
    -------
    tuple of numpy.float64
    """
    return _extent_vectors("PressureForce", locations, ctxt)


@no_runtime_type_check
def viscous_force(
    locations: "Iterable[str] | Iterable[SettingsBase[DictStateType]]",
    ctxt: "Solver | SettingsBase[DictStateType] | None" = None,
) -> tuple[np.float64, ...]:
    """Compute the viscous force acting on the location(s) specified (should be walls)
    as a vector.

    Parameters
    ----------
    locations : Iterable[str] | Iterable[SettingsBase]
    ctxt : Solver | SettingsBase, optional
    Returns
    -------
    tuple of numpy.float64
    """
    return _extent_vectors("ViscousForce", locations, ctxt)


@no_runtime_type_check
def moment(
    expression: "str | VariableDescriptor | Group",
    locations: "Iterable[str] | Iterable[SettingsBase[DictStateType]]",
    ctxt: "Solver | SettingsBase[DictStateType] | None" = None,
) -> tuple[np.float64, ...]:
    """Compute  the moment vector about the specified point (which can be single-valued
    expression) for the specified location(s).

    Parameters
    ----------
    expression : str | VariableDescriptor | Group
    locations : Iterable[str] | Iterable[SettingsBase]
    ctxt : Solver | SettingsBase, optional
    Returns
    -------
    tuple of numpy.float64
    """
    return _extent_moment_vector("Moment", expression, locations, ctxt)


@no_runtime_type_check
def minimum(
    expression: "str | VariableDescriptor | Group",
    locations: "Iterable[str] | Iterable[SettingsBase[DictStateType]]",
    ctxt: "Solver | SettingsBase[DictStateType] | None" = None,
) -> float:
    """Compute the minimum of the specified expression over the specified locations.

    Parameters
    ----------
    expression : str | VariableDescriptor | Group
    locations : Iterable[str] | Iterable[SettingsBase]
    ctxt : Solver | SettingsBase, optional
    Returns
    -------
    float
    """
    return _limit(min, expression, locations, ctxt)


@no_runtime_type_check
def maximum(
    expression: "str | VariableDescriptor | Group",
    locations: "Iterable[str] | Iterable[SettingsBase[DictStateType]]",
    ctxt: "Solver | SettingsBase[DictStateType] | None" = None,
) -> float:
    """Compute the maximum of the specified expression over the specified locations.

    Parameters
    ----------
    expression : str | VariableDescriptor | Group
    locations : Iterable[str] | Iterable[SettingsBase]
    ctxt : Solver | SettingsBase, optional
    Returns
    -------
    float
    """
    return _limit(max, expression, locations, ctxt)


@no_runtime_type_check
def mass_average(
    expression: "str | VariableDescriptor | Group",
    locations: "Iterable[str] | Iterable[SettingsBase[DictStateType]]",
    ctxt: "Solver | SettingsBase[DictStateType] | None" = None,
) -> float | npt.NDArray[np.float64]:
    """Compute the mass-weighted average value of the specified expression over the
    specified locations.

    Parameters
    ----------
    expression : str | VariableDescriptor | Group
    locations : Iterable[str] | Iterable[SettingsBase]
    ctxt : Solver | SettingsBase, optional
    Returns
    -------
    float or numpy.ndarray
    """
    return _extent_average("Mass", expression, locations, ctxt)


@no_runtime_type_check
def mass_integral(
    expression: "str | VariableDescriptor | Group",
    locations: "Iterable[str] | Iterable[SettingsBase[DictStateType]]",
    ctxt: "Solver | SettingsBase[DictStateType] | None" = None,
) -> float | npt.NDArray[np.float64]:
    """Compute the total mass-weighted value of the specified expression over the
    specified locations.

    Parameters
    ----------
    expression : str | VariableDescriptor | Group
    locations : Iterable[str] | Iterable[SettingsBase]
    ctxt : Solver | SettingsBase, optional
    Returns
    -------
    float or numpy.ndarray
    """
    return _extent_integrated_average("Mass", expression, locations, ctxt)


@no_runtime_type_check
def mass_flow_average(
    expression: "str | VariableDescriptor | Group",
    locations: "Iterable[str] | Iterable[SettingsBase[DictStateType]]",
    ctxt: "Solver | SettingsBase[DictStateType] | None" = None,
) -> float | npt.NDArray[np.float64]:
    """Compute the mass-flow-weighted average value of the specified expression over the
    specified locations.

    Parameters
    ----------
    expression : str | VariableDescriptor | Group
    locations : Iterable[str] | Iterable[SettingsBase]
    ctxt : Solver | SettingsBase, optional
    Returns
    -------
    float or numpy.ndarray
    """
    return _extent_average("MassFlow", expression, locations, ctxt)


@no_runtime_type_check
def mass_flow_average_absolute(
    expression: "str | VariableDescriptor | Group",
    locations: "Iterable[str] | Iterable[SettingsBase[DictStateType]]",
    ctxt: "Solver | SettingsBase[DictStateType] | None" = None,
) -> float | npt.NDArray[np.float64]:
    """Compute the absolute mass-flow-weighted average of the specified expression.

    Parameters
    ----------
    expression : str | VariableDescriptor | Group
    locations : Iterable[str] | Iterable[SettingsBase]
    ctxt : Solver | SettingsBase, optional
    Returns
    -------
    float or numpy.ndarray
    """
    return _extent_expression(
        "MassFlowAveAbs", "MassFlowAveAbs", expression, locations, ctxt
    )


@no_runtime_type_check
def mass_flow_integral(
    expression: "str | VariableDescriptor | Group",
    locations: "Iterable[str] | Iterable[SettingsBase[DictStateType]]",
    ctxt: "Solver | SettingsBase[DictStateType] | None" = None,
) -> float | npt.NDArray[np.float64]:
    """Compute the total mass flow over the specified locations.

    Parameters
    ----------
    expression : str | VariableDescriptor | Group
    locations : Iterable[str] | Iterable[SettingsBase]
    ctxt : Solver | SettingsBase, optional
    Returns
    -------
    float or numpy.ndarray
    """
    return _extent_integrated_average("MassFlow", expression, locations, ctxt)


@no_runtime_type_check
def mass_flow(
    locations: "Iterable[str] | Iterable[SettingsBase[DictStateType]]",
    ctxt: "Solver | SettingsBase[DictStateType] | None" = None,
) -> float:
    """Compute the total mass flow rate of the specified locations.

    Parameters
    ----------
    locations : Iterable[str] | Iterable[SettingsBase]
    ctxt : Solver | SettingsBase, optional
    Returns
    -------
    float
    """
    return _extent("MassFlow", locations, ctxt)


@no_runtime_type_check
def sum(
    expression: "str | VariableDescriptor | Group",
    locations: "Iterable[str] | Iterable[SettingsBase[DictStateType]]",
    weight: str | Weight,
    ctxt: "Solver | SettingsBase[DictStateType] | None" = None,
) -> float | npt.NDArray[np.float64]:
    """Compute the sum of the specified expression over the specified locations.

    Parameters
    ----------
    expression : str | VariableDescriptor | Group
    locations : Iterable[str] | Iterable[SettingsBase]
    weight: str | Weight
    ctxt : Solver | SettingsBase, optional
    Returns
    -------
    float or numpy.ndarray
    """
    return _extent_expression("Sum", "Sum", expression, locations, ctxt, weight=weight)


@no_runtime_type_check
def sum_if(
    expression: "str | VariableDescriptor | Group",
    condition: str,
    locations: "Iterable[str] | Iterable[SettingsBase[DictStateType]]",
    weight: str | Weight,
    ctxt: "Solver | SettingsBase[DictStateType] | None" = None,
) -> float | npt.NDArray[np.float64]:
    """Compute the sum of the specified expression over the specified locations if a
    condition is satisfied.

    Parameters
    ----------
    expression : str | VariableDescriptor | Group
    condition: str
    locations : Iterable[str] | Iterable[SettingsBase]
    weight: str | Weight
    ctxt : Solver | SettingsBase, optional
    Returns
    -------
    float or numpy.ndarray
    """
    return _extent_expression(
        "SumIf",
        "SumIf",
        expression,
        locations,
        ctxt,
        weight=weight,
        condition=condition,
    )
