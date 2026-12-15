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

from pathlib import Path
import sys
import warnings

import pytest

import ansys.fluent.core as pyfluent
from ansys.fluent.core.execution.docker.utils import get_grpc_launcher_args_for_gh_runs


def _in_venv():
    return sys.prefix != sys.base_prefix


def _get_grpc_version_in_pyfluent_env():
    import grpc

    return grpc.__version__


def _get_grpc_version_in_fluent_env(launch_kwargs=None):
    session = pyfluent.launch_fluent(**(launch_kwargs or {}))
    session.scheme.eval('(%py-exec "import grpc")')
    return session.scheme.eval('(%py-eval "grpc.__version__")')


def _is_pyconsole_activated(session):
    return session.scheme.eval("(%cx-pyconsole-activated?)")


def _transcript_has_errors(session):
    cmd = """(%py-eval (format #f "open(r'~a').read()" (cx-get-session-transcript-filename)))"""
    transcript = session.scheme.eval(cmd)
    lines = transcript.splitlines()
    error_lines = []
    for line in lines:
        if line.startswith("Error:"):
            error_lines.append(line)
    print(f"Transcript contains {len(error_lines)} error lines:")
    for line in error_lines:
        print(line)
    return len(error_lines) > 0


# Note: this test won't work with editable install of PyFluent because the PyFluent package files are not copied
# to the expected location in the Fluent container. To run this test, install PyFluent without the -e option.
@pytest.mark.fluent_version("dev")
def test_pyconsole_launch():
    if not _in_venv():
        pytest.skip("This test must be run in a virtual environment.")

    grpc_kwds = get_grpc_launcher_args_for_gh_runs()
    grpc_version_pyfluent = _get_grpc_version_in_pyfluent_env()
    grpc_version_fluent = _get_grpc_version_in_fluent_env(launch_kwargs=grpc_kwds)
    if grpc_version_pyfluent != grpc_version_fluent:
        warnings.warn(
            f"gRPC version mismatch: PyFluent has {grpc_version_pyfluent}, "
            f"Fluent has {grpc_version_fluent}.",
            stacklevel=1,
        )

    src_pyfluent_dir = str(Path(pyfluent.__file__).parents[3])
    version_for_file_name = pyfluent.FluentVersion.current_dev().number
    dst_pyfluent_dir = f"/ansys_inc/v{version_for_file_name}/commonfiles/CPython/3_10/linx64/Release/Ansys/PyFluentCore"
    solver_container_dict = pyfluent.launch_fluent(
        start_container=True, dry_run=True, py=True, **grpc_kwds
    )
    solver_container_dict["volumes"].append(f"{src_pyfluent_dir}:{dst_pyfluent_dir}")
    solver_session = pyfluent.launch_fluent(
        container_dict=solver_container_dict, **grpc_kwds
    )
    assert solver_session is not None
    assert _is_pyconsole_activated(solver_session) is True
    assert _transcript_has_errors(solver_session) is False

    meshing_container_dict = pyfluent.launch_fluent(
        start_container=True,
        dry_run=True,
        py=True,
        mode=pyfluent.FluentMode.MESHING,
        **grpc_kwds,
    )
    meshing_container_dict["volumes"].append(f"{src_pyfluent_dir}:{dst_pyfluent_dir}")
    meshing_session = pyfluent.launch_fluent(
        container_dict=meshing_container_dict, **grpc_kwds
    )
    assert meshing_session is not None
    assert _is_pyconsole_activated(meshing_session) is True
    assert _transcript_has_errors(meshing_session) is False


@pytest.mark.parametrize(
    "pyfluent_version, fluent_version",
    [("1.86.0", "1.84.1"), ("1.84.1", "1.86.0"), ("1.84.1", "1.84.1")],
)
def test_pyconsole_grpc_version_mismatch(
    mocker, recwarn, pyfluent_version, fluent_version
):
    module = sys.modules[__name__]
    mocker.patch.object(module, "_in_venv", return_value=True)
    mocker.patch.object(module, "get_grpc_launcher_args_for_gh_runs", return_value={})
    mocker.patch.object(
        module, "_get_grpc_version_in_pyfluent_env", return_value=pyfluent_version
    )
    mocker.patch.object(
        module, "_get_grpc_version_in_fluent_env", return_value=fluent_version
    )
    mocker.patch.object(module, "_is_pyconsole_activated", return_value=True)
    mocker.patch.object(module, "_transcript_has_errors", return_value=False)
    launch = mocker.patch.object(
        pyfluent,
        "launch_fluent",
        side_effect=[{"volumes": []}, object(), {"volumes": []}, object()],
    )

    test_pyconsole_launch()

    assert launch.call_count == 4
    if pyfluent_version != fluent_version:
        warning = recwarn.pop(UserWarning)
        assert pyfluent_version in str(warning.message)
        assert fluent_version in str(warning.message)
    assert not recwarn
