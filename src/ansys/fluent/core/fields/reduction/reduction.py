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

"""High-level user-facing API for retrieving reduction data from Fluent."""

__all__ = ["Reduction"]

from collections.abc import Iterable
from typing import TYPE_CHECKING
import weakref

from ansys.fluent.core._type_checking import no_runtime_type_check
from ansys.fluent.core.diagnostics.exceptions import DisallowedValuesError
from ansys.fluent.core.fields.reduction.abstract_reduction import AbstractReduction
from ansys.fluent.core.fields.reduction.functional import Weight
from ansys.units import VariableDescriptor

if TYPE_CHECKING:
    from ansys.fluent.core._tools.settings.state_types import DictStateType
    from ansys.fluent.core.solver.flobject import Group, SettingsBase
    from ansys.fluent.core.solver.session.solver import Solver

Path = list[tuple[str, str]]


# The hints use names imported only for type checking (see abstract_reduction.py).
@no_runtime_type_check
class Reduction(AbstractReduction):
    """Reduction backed by the Reduction gRPC service."""

    # A weak proxy to the solver session, set by ``set_context``. Declared here
    # without a value so runtime type-checkers do not evaluate the hint.
    ctxt: "weakref.CallableProxyType[Solver] | None"

    def __init__(self, service) -> None:
        """Initialize Reduction."""
        self.service = service
        self.ctxt = None

    def set_context(self, ctxt: "Solver") -> None:
        """Set the context over which reduction service should operate."""
        self.ctxt = weakref.proxy(ctxt)

    def _validate_str_location(self, loc: str):
        if not self.ctxt:
            return
        if all(
            loc not in names()
            for names in (
                self.ctxt.fields.field_data.surfaces,
                self.ctxt.settings.setup.cell_zone_conditions,
            )
        ):
            raise ValueError(f"Invalid location input: '{loc}'")

    def _validate_locations(self, locations):
        if isinstance(locations, list) and not locations:
            raise ValueError("No locations specified.")
        for loc in locations:
            if isinstance(loc, Iterable) and not isinstance(loc, (str, bytes)):
                raise DisallowedValuesError("location", loc, list(loc))
            if isinstance(loc, str):
                self._validate_str_location(loc)

    def area(
        self,
        locations: "Iterable[str] | Iterable[SettingsBase[DictStateType]]",
        ctxt: "Solver | SettingsBase[DictStateType] | None" = None,
    ) -> float:
        """Get area."""
        self._validate_locations(locations=locations)
        return self.service.area(locations, ctxt)

    def area_average(
        self,
        expression: "str | VariableDescriptor | Group",
        locations: "Iterable[str] | Iterable[SettingsBase[DictStateType]]",
        ctxt: "Solver | SettingsBase[DictStateType] | None" = None,
    ) -> float | list[float]:
        """Get area average."""
        self._validate_locations(locations=locations)
        return self.service.area_average(expression, locations, ctxt)

    def area_integral(
        self,
        expression: "str | VariableDescriptor | Group",
        locations: "Iterable[str] | Iterable[SettingsBase[DictStateType]]",
        ctxt: "Solver | SettingsBase[DictStateType] | None" = None,
    ) -> float | list[float]:
        """Get area integral."""
        self._validate_locations(locations=locations)
        return self.service.area_integral(expression, locations, ctxt)

    def centroid(
        self,
        locations: "Iterable[str] | Iterable[SettingsBase[DictStateType]]",
        ctxt: "Solver | SettingsBase[DictStateType] | None" = None,
    ) -> tuple[float, float, float]:
        """Get centroid."""
        self._validate_locations(locations=locations)
        return self.service.centroid(locations, ctxt)

    def count(
        self,
        locations: "Iterable[str] | Iterable[SettingsBase[DictStateType]]",
        ctxt: "Solver | SettingsBase[DictStateType] | None" = None,
    ) -> float:
        """Count the number of faces or cells within the locations."""
        self._validate_locations(locations=locations)
        return self.service.count(locations, ctxt)

    def count_if(
        self,
        condition: str,
        locations: "Iterable[str] | Iterable[SettingsBase[DictStateType]]",
        ctxt: "Solver | SettingsBase[DictStateType] | None" = None,
    ) -> float:
        """Count the number of faces or cells where the specified condition is satisfied."""
        self._validate_locations(locations=locations)
        return self.service.count_if(condition, locations, ctxt)

    def force(
        self,
        locations: "Iterable[str] | Iterable[SettingsBase[DictStateType]]",
        ctxt: "Solver | SettingsBase[DictStateType] | None" = None,
    ) -> tuple[float, float, float]:
        """Get force."""
        self._validate_locations(locations=locations)
        return self.service.force(locations, ctxt)

    def mass_average(
        self,
        expression: "str | VariableDescriptor | Group",
        locations: "Iterable[str] | Iterable[SettingsBase[DictStateType]]",
        ctxt: "Solver | SettingsBase[DictStateType] | None" = None,
    ) -> float | list[float]:
        """Get mass average."""
        self._validate_locations(locations=locations)
        return self.service.mass_average(expression, locations, ctxt)

    def mass_flow_average(
        self,
        expression: "str | VariableDescriptor | Group",
        locations: "Iterable[str] | Iterable[SettingsBase[DictStateType]]",
        ctxt: "Solver | SettingsBase[DictStateType] | None" = None,
    ) -> float | list[float]:
        """Get mass flow average."""
        self._validate_locations(locations=locations)
        return self.service.mass_flow_average(expression, locations, ctxt)

    def mass_flow_average_absolute(
        self,
        expression: "str | VariableDescriptor | Group",
        locations: "Iterable[str] | Iterable[SettingsBase[DictStateType]]",
        ctxt: "Solver | SettingsBase[DictStateType] | None" = None,
    ) -> float | list[float]:
        """Compute the mass flow average of the absolute value of the given expression."""
        self._validate_locations(locations=locations)
        return self.service.mass_flow_average_absolute(expression, locations, ctxt)

    def mass_flow_integral(
        self,
        expression: "str | VariableDescriptor | Group",
        locations: "Iterable[str] | Iterable[SettingsBase[DictStateType]]",
        ctxt: "Solver | SettingsBase[DictStateType] | None" = None,
    ) -> float | list[float]:
        """Get mass flow integral."""
        self._validate_locations(locations=locations)
        return self.service.mass_flow_integral(expression, locations, ctxt)

    def mass_integral(
        self,
        expression: "str | VariableDescriptor | Group",
        locations: "Iterable[str] | Iterable[SettingsBase[DictStateType]]",
        ctxt: "Solver | SettingsBase[DictStateType] | None" = None,
    ) -> float | list[float]:
        """Get mass integral."""
        self._validate_locations(locations=locations)
        return self.service.mass_integral(expression, locations, ctxt)

    def maximum(
        self,
        expression: "str | VariableDescriptor | Group",
        locations: "Iterable[str] | Iterable[SettingsBase[DictStateType]]",
        ctxt: "Solver | SettingsBase[DictStateType] | None" = None,
    ) -> float:
        """Get maximum."""
        self._validate_locations(locations=locations)
        return self.service.maximum(expression, locations, ctxt)

    def minimum(
        self,
        expression: "str | VariableDescriptor | Group",
        locations: "Iterable[str] | Iterable[SettingsBase[DictStateType]]",
        ctxt: "Solver | SettingsBase[DictStateType] | None" = None,
    ) -> float:
        """Get minimum."""
        self._validate_locations(locations=locations)
        return self.service.minimum(expression, locations, ctxt)

    def pressure_force(
        self,
        locations: "Iterable[str] | Iterable[SettingsBase[DictStateType]]",
        ctxt: "Solver | SettingsBase[DictStateType] | None" = None,
    ) -> tuple[float, float, float]:
        """Get pressure force."""
        self._validate_locations(locations=locations)
        return self.service.pressure_force(locations, ctxt)

    def viscous_force(
        self,
        locations: "Iterable[str] | Iterable[SettingsBase[DictStateType]]",
        ctxt: "Solver | SettingsBase[DictStateType] | None" = None,
    ) -> tuple[float, float, float]:
        """Get viscous force."""
        self._validate_locations(locations=locations)
        return self.service.viscous_force(locations, ctxt)

    def volume(
        self,
        locations: "Iterable[str] | Iterable[SettingsBase[DictStateType]]",
        ctxt: "Solver | SettingsBase[DictStateType] | None" = None,
    ) -> float:
        """Get volume."""
        self._validate_locations(locations=locations)
        return self.service.volume(locations, ctxt)

    def volume_average(
        self,
        expression: "str | VariableDescriptor | Group",
        locations: "Iterable[str] | Iterable[SettingsBase[DictStateType]]",
        ctxt: "Solver | SettingsBase[DictStateType] | None" = None,
    ) -> float | list[float]:
        """Get volume average."""
        self._validate_locations(locations=locations)
        return self.service.volume_average(expression, locations, ctxt)

    def volume_integral(
        self,
        expression: "str | VariableDescriptor | Group",
        locations: "Iterable[str] | Iterable[SettingsBase[DictStateType]]",
        ctxt: "Solver | SettingsBase[DictStateType] | None" = None,
    ) -> float | list[float]:
        """Get volume integral."""
        self._validate_locations(locations=locations)
        return self.service.volume_integral(expression, locations, ctxt)

    def moment(
        self,
        expression: "str | VariableDescriptor | Group",
        locations: "Iterable[str] | Iterable[SettingsBase[DictStateType]]",
        ctxt: "Solver | SettingsBase[DictStateType] | None" = None,
    ) -> tuple[float, float, float]:
        """Get moment."""
        self._validate_locations(locations=locations)
        return self.service.moment(expression, locations, ctxt)

    def sum(
        self,
        expression: "str | VariableDescriptor | Group",
        locations: "Iterable[str] | Iterable[SettingsBase[DictStateType]]",
        weight: str | Weight,
        ctxt: "Solver | SettingsBase[DictStateType] | None" = None,
    ) -> float | list[float]:
        """Get sum."""
        self._validate_locations(locations=locations)
        return self.service.sum(expression, locations, weight, ctxt)

    def sum_if(
        self,
        expression: "str | VariableDescriptor | Group",
        condition: str,
        locations: "Iterable[str] | Iterable[SettingsBase[DictStateType]]",
        weight: str | Weight,
        ctxt: "Solver | SettingsBase[DictStateType] | None" = None,
    ) -> float | list[float]:
        """Compute the weighted sum of the expression at locations where the given condition is satisfied."""
        self._validate_locations(locations=locations)
        return self.service.sum_if(expression, condition, locations, weight, ctxt)
