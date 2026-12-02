"""Run the FSI user case and visualize flow fields and beam motion.

Quick start (from the project root)::

    python -m pip install -e ".[test]"
    python examples/run_fsi_case.py

The default case is ``cases/turek_hron_fsi1.json``. It describes a 2.5 m by
0.41 m channel, a 0.05 m-radius fixed cylinder, and a 0.35 m cantilever beam.
Its uniform fluid mesh is 120 by 24 cells, so ``dx = 2.5 / 120`` m and
``dy = 0.41 / 24`` m. The mesh counts and solver/material values can be edited
in that JSON file.

Use ``--case PATH`` to load another case, ``--nx N --ny N`` to override mesh
counts, or ``--steps N`` to set an outer-step limit. Use ``--end-time T`` to
stop at a physical simulation time instead. If both are supplied, the run
stops at whichever limit is reached first. Each physical time step performs
bounded fluid/structure inner iterations and advances only after their
coupling residual meets tolerance. The solver also reports elapsed physical
time from its stability-limited steps.

The default ``--mode save`` writes final PNGs to ``results/fsi_turek_hron/``.
Use ``--mode live`` to update the same flow/pressure and beam-history plots
after every completed iteration; the live windows remain open until closed and
save to the same PNG filenames. Live mode requires an interactive Matplotlib
backend. ``--show`` opens the final saved plots in save mode; live mode opens
its windows automatically.
For example::

    python examples/run_fsi_case.py --case cases/turek_hron_fsi1.json --end-time 0.25 --nx 160 --ny 32 --mode live

This is a compact benchmark-oriented prototype; it is not a validated
reproduction of published Turek-Hron results.
"""

from __future__ import annotations

import argparse
import json
from dataclasses import replace
from pathlib import Path
from typing import Any

from fsi import FSISettings, FSISolver, LiveFSIPlotter, plot_fsi_result

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CASE = PROJECT_ROOT / "cases" / "turek_hron_fsi1.json"
DEFAULT_OUTPUT = PROJECT_ROOT / "results" / "fsi_turek_hron"


def _read_case(path: Path) -> tuple[str, str, FSISettings]:
    """Load case metadata and validated solver settings from a JSON file."""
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
    return case_id, description, FSISettings(**settings_data)


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--case", type=Path, default=DEFAULT_CASE, help="JSON case file")
    parser.add_argument(
        "--output",
        type=Path,
        default=DEFAULT_OUTPUT,
        help="directory for PNG visualizations",
    )
    parser.add_argument("--steps", type=int, help="override the case's max_steps")
    parser.add_argument(
        "--end-time",
        type=float,
        help="override the case's physical end_time in seconds",
    )
    parser.add_argument("--nx", type=int, help="override the number of x cells")
    parser.add_argument("--ny", type=int, help="override the number of y cells")
    parser.add_argument(
        "--mode",
        choices=("save", "live"),
        default="save",
        help="save final plots or update the visualization every iteration",
    )
    parser.add_argument("--show", action="store_true", help="display plots after saving")
    args = parser.parse_args()
    if args.steps is not None and args.steps < 1:
        parser.error("--steps must be positive")
    if args.end_time is not None and args.end_time <= 0.0:
        parser.error("--end-time must be positive")
    if args.nx is not None and args.nx < 4:
        parser.error("--nx must be at least 4")
    if args.ny is not None and args.ny < 4:
        parser.error("--ny must be at least 4")
    case_id, description, settings = _read_case(args.case)
    changes: dict[str, Any] = {
        key: value
        for key, value in (
            ("max_steps", args.steps),
            ("nx", args.nx),
            ("ny", args.ny),
            ("end_time", args.end_time),
        )
        if value is not None
    }
    if args.end_time is not None and args.steps is None:
        changes["max_steps"] = None
    if changes:
        settings = replace(settings, **changes)
    live_plotter = None
    if args.mode == "live":
        live_plotter = LiveFSIPlotter(settings, args.output)
        result = FSISolver(settings).run(observer=live_plotter)
        plot_paths = live_plotter.finish()
    else:
        result = FSISolver(settings).run()
        plot_paths = plot_fsi_result(result, args.output, show=args.show)
    final = result.history[-1]
    print(f"Case: {case_id} | {description}")
    print(f"Mesh: {settings.nx} x {settings.ny} cells")
    print(
        f"Cell size: dx={settings.width / settings.nx:.6g} m, "
        f"dy={settings.height / settings.ny:.6g} m"
    )
    print(f"Completed {result.steps} steps at t={result.final_time:.6g} s")
    print(
        f"Termination: {result.termination_reason}; "
        f"all completed time steps converged: {result.converged}"
    )
    print(f"Maximum speed: {final.max_speed:.6g} m/s")
    print(f"Maximum divergence: {final.max_divergence:.6g} 1/s")
    print(f"Beam tip displacement: {final.beam_tip_displacement:.6g} m")
    print(f"Field visualization: {plot_paths['fields']}")
    print(f"Beam history: {plot_paths['history']}")


if __name__ == "__main__":
    main()
