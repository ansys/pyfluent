# Copyright (C) 2021 - 2026 Synopsys, Inc. and ANSYS, Inc. All rights reserved.
# SPDX-License-Identifier: MIT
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

"""Abstract contract for Fluent reduction operations."""

from abc import ABC, abstractmethod
from collections.abc import Iterable
from typing import TYPE_CHECKING

from ansys.fluent.core._type_checking import no_runtime_type_check
from ansys.fluent.core.fields.reduction.functional import Weight
from ansys.units import VariableDescriptor

if TYPE_CHECKING:
    from ansys.fluent.core._tools.settings.state_types import DictStateType
    from ansys.fluent.core.solver.flobject import Group, SettingsBase
    from ansys.fluent.core.solver.session.solver import Solver

__all__ = ("AbstractReduction",)

# Parameter types used by every reduction (all verified against a live Fluent):
#   expression: a Fluent expression string, a ``VariableCatalog`` entry (a
#       ``VariableDescriptor``), or a named-expression settings object (``Group``).
#   locations: location names (list, tuple, or a settings container such as
#       ``setup.boundary_conditions.velocity_inlet``) or settings objects.
#   ctxt: the solver session, or any settings object that belongs to it.
# ``Solver`` cannot be imported at runtime (circular import), so the hints are
# strings and runtime type-checkers must skip this class.


@no_runtime_type_check
class AbstractReduction(ABC):
    """Abstract interface for area, volume, force, and statistical reductions."""

    @abstractmethod
    def area(
        self,
        locations: "Iterable[str] | Iterable[SettingsBase[DictStateType]]",
        ctxt: "Solver | SettingsBase[DictStateType] | None" = None,
    ) -> float:
        """Get area."""
        pass

    @abstractmethod
    def area_average(
        self,
        expression: "str | VariableDescriptor | Group",
        locations: "Iterable[str] | Iterable[SettingsBase[DictStateType]]",
        ctxt: "Solver | SettingsBase[DictStateType] | None" = None,
    ) -> float | list[float]:
        """Get area average."""
        pass

    @abstractmethod
    def area_integral(
        self,
        expression: "str | VariableDescriptor | Group",
        locations: "Iterable[str] | Iterable[SettingsBase[DictStateType]]",
        ctxt: "Solver | SettingsBase[DictStateType] | None" = None,
    ) -> float | list[float]:
        """Get area integral."""
        pass

    @abstractmethod
    def centroid(
        self,
        locations: "Iterable[str] | Iterable[SettingsBase[DictStateType]]",
        ctxt: "Solver | SettingsBase[DictStateType] | None" = None,
    ) -> tuple[float, float, float]:
        """Get centroid."""
        pass

    @abstractmethod
    def count(
        self,
        locations: "Iterable[str] | Iterable[SettingsBase[DictStateType]]",
        ctxt: "Solver | SettingsBase[DictStateType] | None" = None,
    ) -> float:
        """Count the number of faces or cells within the locations."""
        pass

    @abstractmethod
    def count_if(
        self,
        condition: str,
        locations: "Iterable[str] | Iterable[SettingsBase[DictStateType]]",
        ctxt: "Solver | SettingsBase[DictStateType] | None" = None,
    ) -> float:
        """Count the number of faces or cells where the specified condition is satisfied."""
        pass

    @abstractmethod
    def force(
        self,
        locations: "Iterable[str] | Iterable[SettingsBase[DictStateType]]",
        ctxt: "Solver | SettingsBase[DictStateType] | None" = None,
    ) -> tuple[float, float, float]:
        """Get force."""
        pass

    @abstractmethod
    def mass_average(
        self,
        expression: "str | VariableDescriptor | Group",
        locations: "Iterable[str] | Iterable[SettingsBase[DictStateType]]",
        ctxt: "Solver | SettingsBase[DictStateType] | None" = None,
    ) -> float | list[float]:
        """Get mass average."""
        pass

    @abstractmethod
    def mass_flow_average(
        self,
        expression: "str | VariableDescriptor | Group",
        locations: "Iterable[str] | Iterable[SettingsBase[DictStateType]]",
        ctxt: "Solver | SettingsBase[DictStateType] | None" = None,
    ) -> float | list[float]:
        """Get mass flow average."""
        pass

    @abstractmethod
    def mass_flow_average_absolute(
        self,
        expression: "str | VariableDescriptor | Group",
        locations: "Iterable[str] | Iterable[SettingsBase[DictStateType]]",
        ctxt: "Solver | SettingsBase[DictStateType] | None" = None,
    ) -> float | list[float]:
        """Compute the mass flow average of the absolute value of the given expression."""
        pass

    @abstractmethod
    def mass_flow_integral(
        self,
        expression: "str | VariableDescriptor | Group",
        locations: "Iterable[str] | Iterable[SettingsBase[DictStateType]]",
        ctxt: "Solver | SettingsBase[DictStateType] | None" = None,
    ) -> float | list[float]:
        """Get mass flow integral."""
        pass

    @abstractmethod
    def mass_integral(
        self,
        expression: "str | VariableDescriptor | Group",
        locations: "Iterable[str] | Iterable[SettingsBase[DictStateType]]",
        ctxt: "Solver | SettingsBase[DictStateType] | None" = None,
    ) -> float | list[float]:
        """Get mass integral."""
        pass

    @abstractmethod
    def maximum(
        self,
        expression: "str | VariableDescriptor | Group",
        locations: "Iterable[str] | Iterable[SettingsBase[DictStateType]]",
        ctxt: "Solver | SettingsBase[DictStateType] | None" = None,
    ) -> float:
        """Get maximum."""
        pass

    @abstractmethod
    def minimum(
        self,
        expression: "str | VariableDescriptor | Group",
        locations: "Iterable[str] | Iterable[SettingsBase[DictStateType]]",
        ctxt: "Solver | SettingsBase[DictStateType] | None" = None,
    ) -> float:
        """Get minimum."""
        pass

    @abstractmethod
    def pressure_force(
        self,
        locations: "Iterable[str] | Iterable[SettingsBase[DictStateType]]",
        ctxt: "Solver | SettingsBase[DictStateType] | None" = None,
    ) -> tuple[float, float, float]:
        """Get pressure force."""
        pass

    @abstractmethod
    def viscous_force(
        self,
        locations: "Iterable[str] | Iterable[SettingsBase[DictStateType]]",
        ctxt: "Solver | SettingsBase[DictStateType] | None" = None,
    ) -> tuple[float, float, float]:
        """Get viscous force."""
        pass

    @abstractmethod
    def volume(
        self,
        locations: "Iterable[str] | Iterable[SettingsBase[DictStateType]]",
        ctxt: "Solver | SettingsBase[DictStateType] | None" = None,
    ) -> float:
        """Get volume."""
        pass

    @abstractmethod
    def volume_average(
        self,
        expression: "str | VariableDescriptor | Group",
        locations: "Iterable[str] | Iterable[SettingsBase[DictStateType]]",
        ctxt: "Solver | SettingsBase[DictStateType] | None" = None,
    ) -> float | list[float]:
        """Get volume average."""
        pass

    @abstractmethod
    def volume_integral(
        self,
        expression: "str | VariableDescriptor | Group",
        locations: "Iterable[str] | Iterable[SettingsBase[DictStateType]]",
        ctxt: "Solver | SettingsBase[DictStateType] | None" = None,
    ) -> float | list[float]:
        """Get volume integral."""
        pass

    @abstractmethod
    def moment(
        self,
        expression: "str | VariableDescriptor | Group",
        locations: "Iterable[str] | Iterable[SettingsBase[DictStateType]]",
        ctxt: "Solver | SettingsBase[DictStateType] | None" = None,
    ) -> tuple[float, float, float]:
        """Get moment."""
        pass

    @abstractmethod
    def sum(
        self,
        expression: "str | VariableDescriptor | Group",
        locations: "Iterable[str] | Iterable[SettingsBase[DictStateType]]",
        weight: str | Weight,
        ctxt: "Solver | SettingsBase[DictStateType] | None" = None,
    ) -> float | list[float]:
        """Get sum."""
        pass

    @abstractmethod
    def sum_if(
        self,
        expression: "str | VariableDescriptor | Group",
        condition: str,
        locations: "Iterable[str] | Iterable[SettingsBase[DictStateType]]",
        weight: str | Weight,
        ctxt: "Solver | SettingsBase[DictStateType] | None" = None,
    ) -> float | list[float]:
        """Compute the weighted sum of the expression at locations where the given condition is satisfied."""
        pass
