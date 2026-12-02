"""Run the steady 3D finite-wing external-flow reference case.

Quick start (from the project root)::

    python -m pip install -e ".[test]"
    python examples/run_finite_wing_case.py
    python examples/run_finite_wing_case.py --mode live

The default case, ``cases/finite_wing_low_re.json``, iterates an incompressible,
laminar steady-flow solution around a finite rectangular wing. Internal
pseudo-time steps are numerical only; the user controls the run with an
iteration count, not a physical end time. The solver writes a mid-span speed/streamline plot, downstream
streamwise-vorticity slices, and a 3D streamline view seeded through the wake.

Angle of attack is accepted from -5 to 20 degrees. Set exactly one of
``inlet_speed``, ``inlet_velocity_x``, or ``inlet_velocity_y`` in the case;
the other velocity components are calculated from the angle. Positive angle
of attack uses a negative y component in the wing-fixed coordinate system.

Use ``--case PATH`` to load another case, ``--angle-of-attack DEG`` to override
the case angle, ``--nx N --ny N --nz N`` to change the mesh, and
``--iterations N`` to set the iteration count. Use ``--mode live`` to update
all final-result plots after every iteration; live mode requires an
interactive Matplotlib backend.

This compact educational solver is intended to show qualitative low-Re
finite-wing flow structure. The wing is voxelized on a uniform grid; the
solution is not a validated aerodynamic benchmark or a high-Re turbulence
calculation.
"""

from __future__ import annotations

import argparse
import json
from dataclasses import replace
from pathlib import Path
from typing import Any

from fvm3d import (
    FiniteWingSettings,
    FiniteWingSolver,
    LiveFiniteWingPlotter,
    plot_finite_wing_result,
)

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CASE = PROJECT_ROOT / "cases" / "finite_wing_low_re.json"
DEFAULT_OUTPUT = PROJECT_ROOT / "results" / "finite_wing_low_re"


def _read_case(path: Path) -> tuple[str, str, FiniteWingSettings]:
    """Load case metadata and validated solver settings from JSON."""
    with path.open("r", encoding="utf-8") as case_file:
        document: Any = json.load(case_file)
    if not isinstance(document, dict):
        raise ValueError("the case document must be a JSON object")
    case_id = document.get("case_id")
    description = document.get("description")
    settings_data = document.get("settings")
    if not isinstance(case_id, str) or not case_id.strip():
        raise ValueError("the case must define a non-empty string case_id")
    if not isinstance(description, str):
        raise ValueError("the case must define a string description")
    if not isinstance(settings_data, dict):
        raise ValueError("the case must define settings as a JSON object")
    return case_id, description, FiniteWingSettings(**settings_data)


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
        "--angle-of-attack",
        type=float,
        help="override the angle of attack in degrees (-5 to 20)",
    )
    parser.add_argument(
        "--iterations", type=int, help="override the steady solver iteration count"
    )
    parser.add_argument("--nx", type=int, help="override x cell count")
    parser.add_argument("--ny", type=int, help="override y cell count")
    parser.add_argument("--nz", type=int, help="override z cell count")
    parser.add_argument(
        "--mode",
        choices=("save", "live"),
        default="save",
        help="save final plots or update all plots after every iteration",
    )
    parser.add_argument(
        "--show",
        action="store_true",
        help="display final plots in save mode (live mode keeps its windows open)",
    )
    args = parser.parse_args()
    if args.iterations is not None and args.iterations < 1:
        parser.error("--iterations must be positive")
    if args.mode == "live" and args.show:
        parser.error("--show cannot be combined with --mode live")
    for name in ("nx", "ny", "nz"):
        value = getattr(args, name)
        if value is not None and value < 4:
            parser.error(f"--{name} must be at least 4")
    if args.angle_of_attack is not None and not -5.0 <= args.angle_of_attack <= 20.0:
        parser.error("--angle-of-attack must be between -5 and 20 degrees")

    case_id, description, settings = _read_case(args.case)
    changes = {
        name: value
        for name, value in (
            ("angle_of_attack_degrees", args.angle_of_attack),
            ("max_iterations", args.iterations),
            ("nx", args.nx),
            ("ny", args.ny),
            ("nz", args.nz),
        )
        if value is not None
    }
    if changes:
        settings = replace(settings, **changes)

    if args.mode == "live":
        live_plotter = LiveFiniteWingPlotter(settings, args.output)
        result = FiniteWingSolver(settings).run(observer=live_plotter)
        plots = live_plotter.finish(result)
    else:
        result = FiniteWingSolver(settings).run()
        plots = plot_finite_wing_result(result, args.output, show=args.show)
    inlet_x, inlet_y, inlet_z = settings.inlet_velocity
    final = result.history[-1]
    print(f"Case: {case_id} | {description}")
    print(f"Mesh: {settings.nx} x {settings.ny} x {settings.nz} cells")
    print(
        f"Inlet velocity: ({inlet_x:.6g}, {inlet_y:.6g}, {inlet_z:.6g}) m/s; "
        f"Re_chord={settings.reynolds_number:.6g}"
    )
    print(
        f"Wing chord/span/thickness: {settings.wing_chord:.6g} / "
        f"{settings.wing_span:.6g} / {settings.wing_thickness:.6g} m"
    )
    print(f"Angle of attack: {settings.angle_of_attack_degrees:.6g} deg")
    print(f"Completed {result.iterations} steady solver iterations.")
    print(
        f"Maximum speed: {final.max_speed:.6g} m/s; "
        f"maximum divergence: {final.max_divergence:.6g} 1/s"
    )
    print(f"Mid-span flow plot: {plots['midspan']}")
    print(f"Tip-vorticity plot: {plots['tip_vorticity']}")
    print(f"3D wake streamlines: {plots['streamlines']}")


if __name__ == "__main__":
    main()
