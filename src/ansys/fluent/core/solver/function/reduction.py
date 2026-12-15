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

"""Compatibility imports for :mod:`ansys.fluent.core.fields.reduction.functional`."""

from ansys.fluent.core.diagnostics.exceptions import BadReductionRequest
from ansys.fluent.core.fields.reduction.functional import (
    Weight,
    area,
    area_average,
    area_integral,
    centroid,
    count,
    count_if,
    force,
    mass_average,
    mass_flow,
    mass_flow_average,
    mass_flow_average_absolute,
    mass_flow_integral,
    mass_integral,
    maximum,
    minimum,
    moment,
    pressure_force,
    sum,
    sum_if,
    viscous_force,
    volume,
    volume_average,
    volume_integral,
    weight,
)

__all__ = (
    "BadReductionRequest",
    "Weight",
    "area",
    "area_average",
    "area_integral",
    "centroid",
    "count",
    "count_if",
    "force",
    "mass_average",
    "mass_flow",
    "mass_flow_average",
    "mass_flow_average_absolute",
    "mass_flow_integral",
    "mass_integral",
    "maximum",
    "minimum",
    "moment",
    "pressure_force",
    "sum",
    "sum_if",
    "viscous_force",
    "volume",
    "volume_average",
    "volume_integral",
    "weight",
)
