"""Run the transient finite-wing case with a 0-to-5-degree AoA ramp.

Quick start (from the project root)::

    python -m pip install -e ".[test]"
    python examples/run_finite_wing_transient_case.py
    python examples/run_finite_wing_transient_case.py --mode live

The default case, ``cases/finite_wing_angle_ramp_transient.json``, linearly
increases angle of attack from 0 to 5 degrees over 5 physical seconds while
holding the freestream speed fixed. Its schedule has one-degree increments at
one-second intervals. Use ``--mode live`` to update the mid-span,
tip-vorticity, and 3D wake-streamline plots after every physical time step.
"""

from __future__ import annotations

import argparse
import json
from math import hypot
from pathlib import Path
from typing import Any

from fvm3d import (
    FiniteWingSettings,
    FiniteWingSolver,
    FiniteWingTransientSettings,
    LiveFiniteWingPlotter,
    plot_finite_wing_result,
)

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CASE = PROJECT_ROOT / "cases" / "finite_wing_angle_ramp_transient.json"
DEFAULT_OUTPUT = PROJECT_ROOT / "results" / "finite_wing_angle_ramp_transient"


def _read_case(
    path: Path,
) -> tuple[str, str, FiniteWingSettings, FiniteWingTransientSettings]:
    """Load case metadata, flow settings, and transient controls from JSON."""
    with path.open("r", encoding="utf-8") as case_file:
        document: Any = json.load(case_file)
    if not isinstance(document, dict):
        raise ValueError("the case document must be a JSON object")
    case_id = document.get("case_id")
    description = document.get("description")
    settings_data = document.get("settings")
    transient_data = document.get("transient")
    if not isinstance(case_id, str) or not case_id.strip():
        raise ValueError("the case must define a non-empty string case_id")
    if not isinstance(description, str):
        raise ValueError("the case must define a string description")
    if not isinstance(settings_data, dict):
        raise ValueError("the case must define settings as a JSON object")
    if not isinstance(transient_data, dict):
        raise ValueError("the case must define transient controls as a JSON object")
    return (
        case_id,
        description,
        FiniteWingSettings(**settings_data),
        FiniteWingTransientSettings(**transient_data),
    )


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--case", type=Path, default=DEFAULT_CASE, help="JSON case file")
    parser.add_argument(
        "--output",
        type=Path,
        default=DEFAULT_OUTPUT,
        help="directory for 3D flow visualizations",
    )
    parser.add_argument(
        "--mode",
        choices=("save", "live"),
        default="save",
        help="save final plots or update all plots after every physical time step",
    )
    parser.add_argument(
        "--show",
        action="store_true",
        help="display final plots in save mode (live mode keeps its windows open)",
    )
    args = parser.parse_args()
    if args.mode == "live" and args.show:
        parser.error("--show cannot be combined with --mode live")

    case_id, description, settings, transient_settings = _read_case(args.case)
    solver = FiniteWingSolver(settings)
    if args.mode == "live":
        live_plotter = LiveFiniteWingPlotter(settings, args.output)
        result = solver.run_transient(transient_settings, observer=live_plotter)
        plots = live_plotter.finish(result)
    else:
        result = solver.run_transient(transient_settings)
        plots = plot_finite_wing_result(result, args.output, show=args.show)

    final = result.history[-1]
    inlet_x, inlet_y, inlet_z = settings.inlet_velocity
    final_time = result.physical_time
    final_angle = result.angle_of_attack_degrees
    if final_time is None or final_angle is None:
        raise RuntimeError("transient solver returned a result without physical time")
    print(f"Case: {case_id} | {description}")
    print(f"Mesh: {settings.nx} x {settings.ny} x {settings.nz} cells")
    print(
        f"Freestream speed: {hypot(inlet_x, inlet_y):.6g} m/s; "
        f"Re_chord={settings.reynolds_number:.6g}"
    )
    print(
        f"Initial inlet velocity: ({inlet_x:.6g}, {inlet_y:.6g}, "
        f"{inlet_z:.6g}) m/s"
    )
    print(
        f"Completed {result.iterations} physical time steps at "
        f"t={final_time:.6g} s; angle of attack={final_angle:.6g} deg"
    )
    print(
        f"Maximum speed: {final.max_speed:.6g} m/s; "
        f"maximum divergence: {final.max_divergence:.6g} 1/s"
    )
    print(f"Mid-span flow plot: {plots['midspan']}")
    print(f"Tip-vorticity plot: {plots['tip_vorticity']}")
    print(f"3D wake streamlines: {plots['streamlines']}")


if __name__ == "__main__":
    main()
