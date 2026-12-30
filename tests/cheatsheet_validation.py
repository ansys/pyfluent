# Copyright (C) 2021 - 2026 Synopsys, Inc. and ANSYS, Inc. All rights reserved.
# SPDX-License-Identifier: MIT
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

"""Execute the Python examples directly from the cheat sheet."""

from contextlib import ExitStack
from dataclasses import dataclass
from pathlib import Path
import re
from uuid import uuid4

from packaging.specifiers import SpecifierSet
from packaging.version import Version
import pytest

import ansys.fluent.core as pyfluent
from ansys.fluent.core import examples
from ansys.fluent.core.execution.docker.utils import get_grpc_launcher_args_for_gh_runs

CHEATSHEET = (
    Path(__file__).resolve().parents[1]
    / "doc"
    / "source"
    / "cheatsheet"
    / "cheat_sheet.qmd"
)
OLDER_CHEATSHEET = CHEATSHEET.with_name("cheat_sheet_24R2_25R2.qmd")
OLDER_CHEATSHEET_VERSION_SPEC = ">=24.2,<25.3"
CHEATSHEETS = (
    ("26R1-and-later", CHEATSHEET, ">=26.1"),
    ("24R2-to-25R2", OLDER_CHEATSHEET, OLDER_CHEATSHEET_VERSION_SPEC),
)

# Section order is checked so added or moved blocks require explicit review.
SECTIONS = (
    "Quick Start",
    "Launch sessions",
    "File I/O",
    "Watertight geometry workflow",
    "Boundary conditions",
    "Materials",
    "Cell zone conditions",
    "Models",
    "Solution",
    "Report definitions",
    "Initialize and solve",
    "Field data access",
    "Field info (allowed values, active status, ranges)",
    "Reduction functions",
    "Solution variables",
)


@dataclass(frozen=True)
class Block:
    section: str
    line: int
    source: str
    path: Path = CHEATSHEET

    def compile(self, source=None):
        source = self.source if source is None else source
        return compile("\n" * (self.line - 1) + source, str(self.path), "exec")


def extract_blocks(text, path=CHEATSHEET):
    """Extract fenced Python blocks, preserving their source locations."""
    lines = text.splitlines(keepends=True)
    blocks = []
    section = None
    start = None
    fence = None
    for index, line in enumerate(lines):
        if fence:
            if re.fullmatch(rf"\s*{re.escape(fence[0])}{{{len(fence)},}}\s*", line):
                if start is not None:
                    blocks.append(
                        Block(section, start + 1, "".join(lines[start:index]), path)
                    )
                start = None
                fence = None
            continue
        heading = re.match(r"^#{1,6}\s+(.+?)\s*$", line)
        if heading:
            section = heading.group(1)
        else:
            opening = re.match(r"^\s*(`{3,}|~{3,})(.*)$", line)
            if opening:
                fence = opening.group(1)
                if re.fullmatch(
                    r"\s*(?:\{python(?:\s[^}]*)?\}|python(?:\s+.*)?)\s*",
                    opening.group(2),
                ):
                    start = index + 1
    if start is not None:
        raise ValueError(f"Unclosed Python block at line {start}")
    return blocks


def checked_blocks(cheatsheet=CHEATSHEET):
    blocks = extract_blocks(cheatsheet.read_text(encoding="utf-8"), cheatsheet)
    sections = tuple(block.section for block in blocks)
    if sections != SECTIONS:
        raise AssertionError(
            f"Cheat sheet blocks changed in {cheatsheet}; update execution setup.\n"
            f"Expected: {SECTIONS}\nFound: {sections}"
        )
    return blocks


def substitute_placeholders(block, replacements):
    """Replace only quoted file placeholders, leaving the example code unchanged."""
    counts = {}

    def replace(match):
        placeholder = match.group(2)
        index = counts.get(placeholder, 0)
        values = replacements.get(placeholder)
        if values is None or index >= len(values):
            raise ValueError(f"Unmapped placeholder {placeholder} in {block.section}")
        counts[placeholder] = index + 1
        return repr(values[index])

    return re.sub(r"""(["'])(<[^<>\n]+>)\1""", replace, block.source)


def _execute_bundled_example(block, namespace, source):
    """Run the example with Fluent's own PyFluent, not the test runner's."""
    meshing = block.section == "Watertight geometry workflow"
    session = namespace["meshing" if meshing else "solver"]
    checks = {
        "Watertight geometry workflow": "assert volume.State() == 'Up-to-date'",
        "Field data access": (
            "assert all(x.size > 0 for x in (abs_pressure, velocity, vertices, centroids))"
        ),
        "Field info (allowed values, active status, ranges)": (
            "assert temp_active and vel_active and len(temp_range) == len(vmag_range) == 2"
        ),
        "Solution variables": (
            "assert 'elbow-fluid' in zones_info.zones\n"
            "values = sv_data.get_data('SV_T', ['elbow-fluid'], 'mixture')['elbow-fluid']\n"
            "assert values.size > 0 and (values == 500).all()"
        ),
    }
    source += "\n" + checks.get(block.section, "")
    # Keep paths, quotes and newlines intact across the Scheme string boundary.
    command = f"exec(bytes.fromhex('{source.encode().hex()}'))"
    try:
        session.scheme.eval(f'(%py-exec "{command}")')
    except RuntimeError as exc:
        raise RuntimeError(f"{block.path}:{block.line}: {block.section}") from exc


def execute_block(block, namespace, case, created_files, replacements):
    """Execute a block and check the observable results."""
    source = substitute_placeholders(block, replacements)
    in_console = block.path == OLDER_CHEATSHEET and block.section not in (
        "Quick Start",
        "Launch sessions",
        "Reduction functions",
    )
    if in_console:
        _execute_bundled_example(block, namespace, source)
    else:
        if block.section == "Solution":
            # The physics examples demonstrate alternatives, not one combined case.
            namespace["solver"].settings.file.read(
                file_type="case-data", file_name=case
            )
        exec(block.compile(source), namespace)
    if block.section == "File I/O":
        assert all(path.is_file() for path in created_files)
    elif in_console:
        return
    elif block.section == "Field data access":
        assert namespace["abs_pressure"]["cold-inlet"].size > 0
        assert namespace["velocity"]["cold-inlet"].size > 0
        assert namespace["vertices"].size > 0
        assert namespace["centroids"].size > 0
    elif block.section == "Reduction functions":
        assert namespace["area"] > 0
    elif block.section == "Solution variables":
        assert "elbow-fluid" in namespace["zones_info"].zone_names
        values = namespace["sv_data"].get_data(
            variable_name=namespace["VC"].TEMPERATURE,
            zone_names=["elbow-fluid"],
            domain_name="mixture",
        )["elbow-fluid"]
        assert values.size > 0
        assert (values == 500).all()


def _connect_for_test(connect, container, namespace, sessions, *args, **kwargs):
    if container:
        kwargs.update(get_grpc_launcher_args_for_gh_runs())
        if kwargs.get("insecure_mode"):
            # Legacy container images cannot reconnect to host-loopback insecurely.
            return namespace["solver"]
        kwargs["allow_remote_host"] = True
    session = connect(*args, **kwargs)
    sessions.append(session)
    return session


@pytest.fixture(scope="module")
def cheatsheet_context(tmp_path_factory, request, cheatsheet, fluent_version_spec):
    """Share sessions and documented state between the ordered examples."""
    monkeypatch = pytest.MonkeyPatch()
    monkeypatch.setattr(
        pyfluent.config, "container_mount_source", pyfluent.config.examples_path
    )
    container = pyfluent.config.launch_fluent_container
    sessions = []
    created_files = []
    namespace = {}

    for cls in (pyfluent.Solver, pyfluent.Meshing):
        factory = cls.from_container if container else cls.from_install
        is_solver = cls is pyfluent.Solver

        def launch(*args, _factory=factory, _is_solver=is_solver, **kwargs):
            version = request.config.getoption("--fluent-version")
            # With -py the 24R2 container can close the socket during cx-version.
            defer_console = (
                cheatsheet == OLDER_CHEATSHEET
                and version is not None
                and Version(version).release[:2] == (24, 2)
            )
            if cheatsheet == OLDER_CHEATSHEET:
                kwargs["py"] = not defer_console
            if container:
                kwargs.update(get_grpc_launcher_args_for_gh_runs())
            elif version:
                kwargs["product_version"] = version
            session = _factory(*args, **kwargs)
            sessions.append(session)
            actual_version = Version(session.get_fluent_version().value)
            if version:
                assert actual_version == Version(version)
            if actual_version not in SpecifierSet(fluent_version_spec):
                pytest.skip(
                    f"{cheatsheet.name} requires Fluent {fluent_version_spec}; "
                    f"launched {actual_version}"
                )
            if defer_console:
                session.scheme.eval("(api-setup-python-console)")
            if _is_solver:
                properties = session.connection_properties
                namespace.update(
                    ip=properties.ip, port=properties.port, password=properties.password
                )
            return session

        monkeypatch.setattr(cls, "from_install", launch)

    connect = pyfluent.Solver.from_connection

    def connect_for_test(*args, **kwargs):
        return _connect_for_test(
            connect, container, namespace, sessions, *args, **kwargs
        )

    monkeypatch.setattr(pyfluent.Solver, "from_connection", connect_for_test)

    if cheatsheet == OLDER_CHEATSHEET:

        def launch_for_test(*, mode, product_version, **kwargs):
            # Let the fixture select the requested installation or container.
            cls = {"solver": pyfluent.Solver, "meshing": pyfluent.Meshing}[mode]
            return cls.from_install(**kwargs)

        monkeypatch.setattr(pyfluent, "launch_fluent", launch_for_test)
        monkeypatch.setattr(pyfluent, "connect_to_fluent", connect_for_test)

    try:
        case = examples.download_file("mixing_elbow.cas.h5", "pyfluent/mixing_elbow")
        examples.download_file("mixing_elbow.dat.h5", "pyfluent/mixing_elbow")
        output_dir = (
            Path(pyfluent.config.examples_path)
            if container
            else tmp_path_factory.mktemp("cheatsheet")
        )
        output_base = f"cheatsheet-{uuid4().hex}"
        case_output = output_dir / f"{output_base}-case.cas.h5"
        data_output = output_dir / f"{output_base}-case-data.cas.h5"
        created_files = [
            case_output,
            data_output,
            output_dir / f"{output_base}-case-data.dat.h5",
        ]
        replacements = {
            "<case_file>": [case],
            # ReadCaseData expects the case filename, not the associated data filename.
            "<data_file>": [case],
            "<output_case_file>": [
                case_output.name if container else str(case_output),
                data_output.name if container else str(data_output),
            ],
        }
        yield namespace, case, created_files, replacements
    finally:
        with ExitStack() as cleanup:
            cleanup.callback(monkeypatch.undo)
            for path in created_files:
                cleanup.callback(path.unlink, missing_ok=True)
            for session in sessions:
                cleanup.callback(session.exit)
