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

"""Explicit names for allowed values that would otherwise collide."""

# Names follow the terminology used by Matplotlib's linestyle and marker references:
# https://matplotlib.org/stable/gallery/lines_bars_and_markers/linestyles.html
# https://matplotlib.org/stable/api/markers_api.html
_LINE_PATTERN_NAMES = {
    "----": "SOLID",
    "- -": "DASHED",
    "....": "DOTTED",
    "-.-.": "DASH_DOT",
    "-..-..": "DASH_DOT_DOT",
    "-...": "DASH_DOT_DOT_DOT",
    "-- -- ": "LONG_DASHED",
}

_MARKER_NAMES = {
    "@": "AT",
    "*": "STAR",
    "x": "CROSS",
    "+": "PLUS",
    ".": "DOT",
    "o": "CIRCLE",
    "(*)": "CIRCLE_STAR",
    "(.)": "CIRCLE_DOT",
    "(+)": "CIRCLE_PLUS",
    "(x)": "CIRCLE_CROSS",
    "(o)": "CIRCLE_CIRCLE",
    "[]": "SQUARE",
    "[*]": "SQUARE_STAR",
    "[.]": "SQUARE_DOT",
    "[x]": "SQUARE_CROSS",
    "<>": "DIAMOND",
    "<*>": "DIAMOND_STAR",
    "<.>": "DIAMOND_DOT",
    "<+>": "DIAMOND_PLUS",
    "/\\": "TRIANGLE_UP",
    "/*\\": "TRIANGLE_UP_STAR",
    "/.\\": "TRIANGLE_UP_DOT",
    "/\\\\": "TRIANGLE_UP_DOUBLE",
    "/*\\\\": "TRIANGLE_UP_DOUBLE_STAR",
    "/.\\\\": "TRIANGLE_UP_DOUBLE_DOT",
    "|>": "TRIANGLE_RIGHT",
    "|*>": "TRIANGLE_RIGHT_STAR",
    "|.>": "TRIANGLE_RIGHT_DOT",
    "<|": "TRIANGLE_LEFT",
    "<*|": "TRIANGLE_LEFT_STAR",
    "<.|": "TRIANGLE_LEFT_DOT",
    "\\\\/": "TRIANGLE_DOWN_DOUBLE",
    "\\\\*/": "TRIANGLE_DOWN_DOUBLE_STAR",
    "\\\\./": "TRIANGLE_DOWN_DOUBLE_DOT",
    "/\\ ": "TRIANGLE_UP_PADDED",
    "/*\\ ": "TRIANGLE_UP_PADDED_STAR",
    "/.\\ ": "TRIANGLE_UP_PADDED_DOT",
    "/ ": "SLASH_PADDED",
    "/* ": "SLASH_STAR_PADDED",
    "/. ": "SLASH_DOT_PADDED",
    "*/": "STAR_SLASH",
    "\\/": "TRIANGLE_DOWN",
    "\\*/": "TRIANGLE_DOWN_STAR",
    "\\./": "TRIANGLE_DOWN_DOT",
}

_CRITERIA_ALLOWED_VALUE_NAMES = {
    ">=": "GREATER_THAN_OR_EQUAL",
    "<=": "LESS_THAN_OR_EQUAL",
}
_CUSTOM_ALLOWED_VALUE_NAMES: dict[str, dict[str, str]] = {
    **dict.fromkeys(
        (
            "design.gradient-based.monitors.curves.child-object-type.line.pattern",
            "design.gradient-based.monitors.curves.child-object-type.line-in-file.pattern",
            "design.sensitivity-analysis.monitors.curves.child-object-type.line.pattern",
            "design.sensitivity-analysis.monitors.curves.child-object-type.line-in-file.pattern",
            "results.graphics.particle-track.child-object-type.curves.child-object-type.line.pattern",
            "results.graphics.pathline.child-object-type.curves.child-object-type.line.pattern",
            "results.plot.cumulative-plot.child-object-type.curves.line.pattern",
            "results.plot.cumulative-plot.child-object-type.curves.line-in-file.pattern",
            "results.plot.histogram.curves.line.pattern",
            "results.plot.histogram.curves.line-in-file.pattern",
            "results.plot.interpolated-data.curves.line.pattern",
            "results.plot.interpolated-data.curves.line-in-file.pattern",
            "results.plot.plot-from-file-list.curves.child-object-type.line.pattern",
            "results.plot.plot-from-file-list.curves.child-object-type.line-in-file.pattern",
            "results.plot.plot-from-file.curves.child-object-type.line.pattern",
            "results.plot.plot-from-file.curves.child-object-type.line-in-file.pattern",
            "results.plot.plot.curves.child-object-type.line.pattern",
            "results.plot.plot.curves.child-object-type.line-in-file.pattern",
            "results.plot.profile-data.curves.line.pattern",
            "results.plot.profile-data.curves.line-in-file.pattern",
            "results.plot.solution-plot.curves.child-object-type.line.pattern",
            "results.plot.solution-plot.curves.child-object-type.line-in-file.pattern",
            "results.plot.xy-plot.child-object-type.curves.child-object-type.line.pattern",
            "solution.monitor.report-plots.child-object-type.curves.child-object-type.line.pattern",
            "solution.monitor.report-plots.child-object-type.curves.child-object-type.line-in-file.pattern",
            "solution.monitor.residual.curves.child-object-type.line.pattern",
            "solution.monitor.residual.curves.child-object-type.line-in-file.pattern",
        ),
        _LINE_PATTERN_NAMES,
    ),
    **dict.fromkeys(
        (
            "design.gradient-based.monitors.curves.child-object-type.marker.symbol",
            "design.gradient-based.monitors.curves.child-object-type.marker-in-file.symbol",
            "results.graphics.particle-track.child-object-type.curves.child-object-type.marker.symbol",
            "results.graphics.pathline.child-object-type.curves.child-object-type.marker.symbol",
            "results.graphics.views.rendering-options.marker-symbol",
            "results.plot.cumulative-plot.child-object-type.curves.marker.symbol",
            "results.plot.cumulative-plot.child-object-type.curves.marker-in-file.symbol",
            "results.plot.histogram.curves.marker.symbol",
            "results.plot.histogram.curves.marker-in-file.symbol",
            "results.plot.interpolated-data.curves.marker.symbol",
            "results.plot.interpolated-data.curves.marker-in-file.symbol",
            "results.plot.plot-from-file-list.curves.child-object-type.marker.symbol",
            "results.plot.plot-from-file-list.curves.child-object-type.marker-in-file.symbol",
            "results.plot.plot-from-file.curves.child-object-type.marker.symbol",
            "results.plot.plot-from-file.curves.child-object-type.marker-in-file.symbol",
            "results.plot.plot.curves.child-object-type.marker.symbol",
            "results.plot.plot.curves.child-object-type.marker-in-file.symbol",
            "results.plot.profile-data.curves.marker.symbol",
            "results.plot.profile-data.curves.marker-in-file.symbol",
            "results.plot.solution-plot.curves.child-object-type.marker.symbol",
            "results.plot.solution-plot.curves.child-object-type.marker-in-file.symbol",
            "results.plot.xy-plot.child-object-type.curves.child-object-type.marker.symbol",
            "setup.profiles.set-preference-profile-point-cloud-data.profile-point-marker",
            "solution.monitor.report-plots.child-object-type.curves.child-object-type.marker.symbol",
            "solution.monitor.report-plots.child-object-type.curves.child-object-type.marker-in-file.symbol",
            "solution.monitor.residual.curves.child-object-type.marker.symbol",
            "solution.monitor.residual.curves.child-object-type.marker-in-file.symbol",
        ),
        _MARKER_NAMES,
    ),
    "results.animations.playback.video.advance-quality.bitrate-scale": {
        **{
            value: f"{value.upper()}_LOWERCASE"
            for value in ("best", "high", "medium", "low")
        },
        **{
            value.title(): f"{value.upper()}_TITLE_CASE"
            for value in ("best", "high", "medium", "low")
        },
    },
    "results.animations.playback.play.player": {
        "<<": "REWIND",
        "<": "STEP_BACK",
        "<|": "PREVIOUS_TRACK",
        "[]": "STOP",
        "|>": "PLAY",
        ">": "STEP_FORWARD",
        ">>": "FAST_FORWARD",
    },
    (
        "parametric-studies.child-object-type.optislang-capabilities.optimize.criteria."
        "add-constraint.criteria"
    ): _CRITERIA_ALLOWED_VALUE_NAMES,
    (
        "parametric-studies.child-object-type.optislang-capabilities.optimize.criteria."
        "child-object-type.criteria"
    ): _CRITERIA_ALLOWED_VALUE_NAMES,
    (
        "parameter-workspace.parametric-studies.child-object-type.optislang-capabilities."
        "optimize.criteria.add-constraint.criteria"
    ): _CRITERIA_ALLOWED_VALUE_NAMES,
    (
        "parameter-workspace.parametric-studies.child-object-type.optislang-capabilities."
        "optimize.criteria.child-object-type.criteria"
    ): _CRITERIA_ALLOWED_VALUE_NAMES,
}
