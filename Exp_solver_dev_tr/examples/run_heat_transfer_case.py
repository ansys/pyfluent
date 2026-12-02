"""Run the steady rectangular-plate heat-transfer case.

Quick start (from the project root)::

    python -m pip install -e ".[test]"
    python examples/run_heat_transfer_case.py

The default case, ``cases/heated_rectangular_plate.json``, solves steady
two-dimensional conduction in a 1 m by 1 m plate. Its top edge is held at
100 degrees C and its bottom edge at 0 degrees C. The left and right edges
are insulated by default and become convective when ``convection_enabled`` is
set to ``true`` in the case file. The uniform cell-centered mesh is 50 by 50;
edit the JSON file to change the plate, conductivity, mesh, or boundary data.
Set an edge temperature to ``null`` to make it insulated when convection is
disabled or convective when enabled.

The runner writes ``heat_plate.png`` under ``results/heat_plate/``. It contains
the cell temperature field and conductive heat-flux vectors. Use ``--case``
to select another JSON case, ``--nx`` / ``--ny`` to override the mesh, and
``--output`` to choose a different output directory. Add ``--show`` to open
the final saved plot, or use ``--mode live`` to watch the temperature field
and heat-flux vectors update during solver iterations. Live mode needs an
interactive Matplotlib backend.

This is a steady-state, constant-conductivity conduction model with optional
surface convection. It does not model bulk fluid flow, internal heat
generation, or radiation.
"""

from __future__ import annotations

import argparse
import json
from dataclasses import replace
from pathlib import Path
from typing import Any

from heat_transfer import (
    HeatSettings,
    HeatSolver,
    LiveHeatPlotter,
    plot_heat_result,
)

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CASE = PROJECT_ROOT / "cases" / "heated_rectangular_plate.json"
DEFAULT_OUTPUT = PROJECT_ROOT / "results" / "heat_plate"


def _read_case(path: Path) -> tuple[str, str, HeatSettings]:
    """Load case metadata and validated plate settings from JSON."""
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
    return case_id, description, HeatSettings(**settings_data)


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--case", type=Path, default=DEFAULT_CASE, help="JSON case file")
    parser.add_argument(
        "--output",
        type=Path,
        default=DEFAULT_OUTPUT,
        help="directory for the temperature plot",
    )
    parser.add_argument("--nx", type=int, help="override the number of x cells")
    parser.add_argument("--ny", type=int, help="override the number of y cells")
    parser.add_argument(
        "--mode",
        choices=("save", "live"),
        default="save",
        help="save the final plot or update the plot during every solver iteration",
    )
    parser.add_argument("--show", action="store_true", help="display the saved plot")
    args = parser.parse_args()
    if args.nx is not None and args.nx < 2:
        parser.error("--nx must be at least 2")
    if args.ny is not None and args.ny < 2:
        parser.error("--ny must be at least 2")

    case_id, description, settings = _read_case(args.case)
    changes = {
        name: value
        for name, value in (("nx", args.nx), ("ny", args.ny))
        if value is not None
    }
    if changes:
        settings = replace(settings, **changes)
    if args.mode == "live":
        live_plotter = LiveHeatPlotter(settings, args.output)
        result = HeatSolver(settings).run(observer=live_plotter)
        plot_path = live_plotter.finish(result)
    else:
        result = HeatSolver(settings).run()
        plot_path = plot_heat_result(result, args.output, show=args.show)
    print(f"Case: {case_id} | {description}")
    print(f"Mesh: {settings.nx} x {settings.ny} cells")
    print(
        f"Cell size: dx={settings.width / settings.nx:.6g} m, "
        f"dy={settings.height / settings.ny:.6g} m"
    )
    print(
        f"Temperature range: {result.temperature_c.min():.6g} to "
        f"{result.temperature_c.max():.6g} deg C"
    )
    print(
        f"Solver iterations: {result.iterations}; converged: {result.converged}; "
        f"relative residual: {result.relative_residual:.6g}"
    )
    if settings.convection_enabled:
        print(
            "Surface convection: enabled; "
            f"h={settings.convection_heat_transfer_coefficient_w_m2_k:.6g} "
            "W/(m^2 K), "
            f"ambient={settings.ambient_temperature_c:.6g} deg C"
        )
    else:
        print("Surface convection: disabled")
    print(f"Temperature and heat-flux plot: {plot_path}")


if __name__ == "__main__":
    main()
