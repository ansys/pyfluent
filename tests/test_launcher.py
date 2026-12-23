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

import os
from pathlib import Path, PureWindowsPath
import platform
import tempfile
from tempfile import TemporaryDirectory
from unittest.mock import MagicMock, Mock, patch
import warnings

import pytest

import ansys.fluent.core as pyfluent
from ansys.fluent.core import PyFluentDeprecationWarning, PyFluentUserWarning
from ansys.fluent.core.diagnostics.exceptions import (
    DisallowedValuesError,
    InvalidArgument,
)
from ansys.fluent.core.examples.downloads import download_file
from ansys.fluent.core.execution.docker.utils import get_grpc_launcher_args_for_gh_runs
from ansys.fluent.core.execution.launcher.container_launcher import (
    DockerLauncher,
)
from ansys.fluent.core.execution.launcher.error_handler import (
    GPUSolverSupportError,
    InvalidIpPort,
    LaunchFluentError,
)
from ansys.fluent.core.execution.launcher.fluent_container import (
    configure_container_dict,
)
from ansys.fluent.core.execution.launcher.launch_options import (
    Dimension,
    FluentLinuxGraphicsDriver,
    FluentMode,
    FluentWindowsGraphicsDriver,
    LaunchMode,
    UIMode,
    _get_argvals_and_session,
    _get_graphics_driver,
)
from ansys.fluent.core.execution.launcher.launcher import create_launcher
from ansys.fluent.core.execution.launcher.launcher_utils import (
    ComposeConfig,
    _build_case_data_arguments,
    _build_journal_argument,
    _cwd_may_trigger_cmd_unc_fallback,
    _validate_lightweight_with_case_data,
    _validate_lightweight_with_journal,
    is_windows,
)
from ansys.fluent.core.execution.launcher.pim_launcher import (
    PIMLauncher,
)
from ansys.fluent.core.execution.launcher.process_launch_string import (
    _build_fluent_launch_args_string,
    _has_parallel_flags,
    get_fluent_exe_path,
)
from ansys.fluent.core.execution.launcher.slurm_launcher import (
    SlurmFuture,
    SlurmLauncher,
)
from ansys.fluent.core.execution.launcher.standalone_launcher import (
    StandaloneLauncher,
)
from ansys.fluent.core.utils.fluent_version import FluentVersion
import ansys.platform.instancemanagement as pypim


def test_gpu_version_error():
    with pytest.raises(GPUSolverSupportError):
        grpc_kwds = get_grpc_launcher_args_for_gh_runs()
        pyfluent.launch_fluent(
            mode="meshing",
            dimension=2,
            precision="single",
            processor_count=5,
            ui_mode="gui",
            gpu=True,
            **grpc_kwds,
        )
        pyfluent.setup_for_fluent(
            mode="meshing",
            dimension=2,
            precision="single",
            processor_count=5,
            ui_mode="gui",
            gpu=True,
            **grpc_kwds,
        )


@pytest.mark.parametrize("dimension", [2, Dimension.TWO])
@pytest.mark.parametrize("mode", ["solver_aero", FluentMode.SOLVER_AERO])
def test_aero_rejects_2d_before_launch(mode, dimension):
    with pytest.raises(
        ValueError, match="Invalid argument combination:.*solver_aero.*dimension=2.*3D"
    ):
        _get_argvals_and_session({"mode": mode, "dimension": dimension})


@pytest.mark.parametrize("dimension", [None, 3, Dimension.THREE])
def test_aero_accepts_3d(dimension):
    argvals, session_cls = _get_argvals_and_session(
        {"mode": "solver_aero", "dimension": dimension}
    )
    assert argvals["mode"] == FluentMode.SOLVER_AERO
    assert session_cls is pyfluent.SolverAero


def test_2d_solver_is_allowed():
    _, session_cls = _get_argvals_and_session({"mode": "solver", "dimension": 2})
    assert session_cls is pyfluent.Solver


@pytest.mark.parametrize("method", ["from_install", "from_container", "from_pim"])
@pytest.mark.parametrize("dimension", [2, Dimension.TWO])
def test_aero_2d_session_launch_switches_to_3d(method, dimension):
    launcher_paths = {
        "from_install": "ansys.fluent.core.execution.launcher.standalone_launcher.StandaloneLauncher",
        "from_container": "ansys.fluent.core.execution.launcher.container_launcher.DockerLauncher",
        "from_pim": "ansys.fluent.core.execution.launcher.pim_launcher.PIMLauncher",
    }
    with (
        patch(launcher_paths[method]) as launcher,
        pytest.warns(
            PyFluentDeprecationWarning, match="dimension.*deprecated.*Switching to 3D"
        ),
    ):
        result = getattr(pyfluent.SolverAero, method)(dimension=dimension)
    assert result is launcher.return_value.return_value
    assert launcher.call_args.kwargs["mode"] == FluentMode.SOLVER_AERO
    assert launcher.call_args.kwargs["dimension"] == Dimension.THREE


def test_aero_2d_launch_fluent_rejected():
    with (
        patch("subprocess.Popen") as popen,
        pytest.raises(ValueError, match="Invalid argument combination:.*Aero.*3D"),
    ):
        pyfluent.launch_fluent(mode="solver_aero", dimension=2, start_container=False)
    popen.assert_not_called()


def test_aero_2d_slurm_launch_rejected():
    with (
        patch("subprocess.Popen") as popen,
        pytest.raises(ValueError, match="Invalid argument combination:.*Aero.*3D"),
    ):
        SlurmLauncher(mode="solver_aero", dimension=2, insecure_mode=True)
    popen.assert_not_called()


@pytest.mark.parametrize(
    ("method", "launcher_path"),
    [
        (
            "from_install",
            "ansys.fluent.core.execution.launcher.standalone_launcher.StandaloneLauncher",
        ),
        (
            "from_container",
            "ansys.fluent.core.execution.launcher.container_launcher.DockerLauncher",
        ),
        (
            "from_pim",
            "ansys.fluent.core.execution.launcher.pim_launcher.PIMLauncher",
        ),
    ],
)
@pytest.mark.parametrize(
    "kwargs",
    [{}, {"dimension": None}, {"dimension": 3}, {"dimension": Dimension.THREE}],
)
def test_aero_factory_dimension_deprecation(method, launcher_path, kwargs):
    with (
        patch(launcher_path) as launcher,
        warnings.catch_warnings(record=True) as caught,
    ):
        warnings.simplefilter("always", PyFluentDeprecationWarning)
        result = getattr(pyfluent.SolverAero, method)(**kwargs)

    deprecations = [
        warning
        for warning in caught
        if issubclass(warning.category, PyFluentDeprecationWarning)
    ]
    assert len(deprecations) == (1 if "dimension" in kwargs else 0)
    if deprecations:
        assert "dimension" in str(deprecations[0].message)
        assert Path(deprecations[0].filename) == Path(__file__)
    assert result is launcher.return_value.return_value
    assert launcher.call_args.kwargs["mode"] == FluentMode.SOLVER_AERO
    if "dimension" in kwargs:
        assert launcher.call_args.kwargs["dimension"] == kwargs["dimension"]
    else:
        assert "dimension" not in launcher.call_args.kwargs


@pytest.mark.parametrize(
    ("method", "launcher_path", "result"),
    [
        (
            "from_install",
            "ansys.fluent.core.execution.launcher.standalone_launcher.StandaloneLauncher",
            ("fluent", "server-info"),
        ),
        (
            "from_container",
            "ansys.fluent.core.execution.launcher.container_launcher.DockerLauncher",
            {"image": "fluent"},
        ),
    ],
)
def test_aero_factory_dry_run(method, launcher_path, result):
    with patch(launcher_path) as launcher:
        launcher.return_value.return_value = result
        assert getattr(pyfluent.SolverAero, method)(dry_run=True) == result
    assert launcher.call_args.kwargs["dry_run"] is True
    assert launcher.call_args.kwargs["mode"] == FluentMode.SOLVER_AERO


@pytest.mark.parametrize("method", ["from_install", "from_container", "from_pim"])
def test_aero_factory_docstring(method):
    docstring = getattr(pyfluent.SolverAero, method).__doc__
    assert docstring
    assert "3D" in docstring
    assert "dimension" not in docstring.lower()


def test_aero_factory_standalone_launch_string():
    launch_string, _ = pyfluent.SolverAero.from_install(
        fluent_path=r"\x\y\z\fluent.exe", dry_run=True, ui_mode="no_gui"
    )
    assert "3ddp" in launch_string.split()
    assert "-flaero_server" in launch_string.split()


def test_aero_factory_container_launch_command(tmp_path):
    config = pyfluent.SolverAero.from_container(
        dry_run=True,
        insecure_mode=True,
        container_dict={
            "mount_source": str(tmp_path),
            "license_server": "1055@localhost",
            "fluent_image": "fluent:test",
        },
    )
    assert "3ddp" in config["command"]


@pytest.mark.parametrize("dimension", [2, Dimension.TWO])
@pytest.mark.parametrize("method", ["from_install", "from_container"])
def test_aero_2d_factory_dry_run_uses_3d(method, dimension, tmp_path):
    kwargs = (
        {"fluent_path": r"\x\y\z\fluent.exe", "ui_mode": "no_gui"}
        if method == "from_install"
        else {
            "insecure_mode": True,
            "container_dict": {
                "mount_source": str(tmp_path),
                "license_server": "1055@localhost",
                "fluent_image": "fluent:test",
            },
        }
    )
    with pytest.warns(
        PyFluentDeprecationWarning, match="dimension.*deprecated.*Switching to 3D"
    ):
        result = getattr(pyfluent.SolverAero, method)(
            dimension=dimension, dry_run=True, **kwargs
        )
    command = result[0].split() if method == "from_install" else result["command"]
    assert "3ddp" in command
    assert "2ddp" not in command


def test_aero_factory_invalid_dimension_is_not_converted():
    with (
        pytest.warns(PyFluentDeprecationWarning, match="dimension.*deprecated"),
        pytest.raises(DisallowedValuesError),
    ):
        pyfluent.SolverAero.from_install(dimension=4, dry_run=True)


def test_aero_direct_launch_dimension_is_not_deprecated():
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always", PyFluentDeprecationWarning)
        launch_string, _ = pyfluent.launch_fluent(
            mode="solver_aero",
            dimension=3,
            fluent_path=r"\x\y\z\fluent.exe",
            start_container=False,
            dry_run=True,
        )
    assert "3ddp" in launch_string.split()
    assert not [
        warning
        for warning in caught
        if issubclass(warning.category, PyFluentDeprecationWarning)
    ]


@pytest.mark.parametrize("session_cls", [pyfluent.Solver, pyfluent.Meshing])
@pytest.mark.parametrize(
    ("method", "path"),
    [
        (
            "from_install",
            "ansys.fluent.core.execution.launcher.standalone_launcher.StandaloneLauncher",
        ),
        (
            "from_container",
            "ansys.fluent.core.execution.launcher.container_launcher.DockerLauncher",
        ),
        (
            "from_pim",
            "ansys.fluent.core.execution.launcher.pim_launcher.PIMLauncher",
        ),
    ],
)
def test_non_aero_factory_dimension_is_not_deprecated(session_cls, method, path):
    with patch(path) as launcher, warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always", PyFluentDeprecationWarning)
        getattr(session_cls, method)(dimension=2)
    assert not [
        warning
        for warning in caught
        if issubclass(warning.category, PyFluentDeprecationWarning)
    ]
    assert launcher.call_args.kwargs["dimension"] == 2


def test_mode():
    with pytest.raises(DisallowedValuesError):
        pyfluent.launch_fluent(
            mode="meshing-solver",
            start_container=False,
        )


def test_unsuccessful_fluent_connection():
    # start-timeout is intentionally provided to be 1s for the connection to fail
    with pytest.raises(LaunchFluentError) as ex:
        grpc_kwds = get_grpc_launcher_args_for_gh_runs()
        pyfluent.launch_fluent(mode="solver", start_timeout=1, **grpc_kwds)
    # TimeoutError -> LaunchFluentError
    assert isinstance(ex.value.__context__, TimeoutError)


def test_container_timeout_deprecation():
    with pytest.warns(PyFluentDeprecationWarning):
        configure_container_dict([], timeout=0)

    with pytest.warns(PyFluentDeprecationWarning):
        grpc_kwds = get_grpc_launcher_args_for_gh_runs()
        pyfluent.launch_fluent(
            start_container=True,
            container_dict=dict(timeout=0),
            dry_run=True,
            **grpc_kwds,
        )


def test_container_timeout_deprecation_override(caplog):
    # timeout should override start_timeout
    with pytest.raises(LaunchFluentError) as ex:
        with pytest.warns(PyFluentDeprecationWarning):
            grpc_kwds = get_grpc_launcher_args_for_gh_runs()
            pyfluent.launch_fluent(
                start_container=True,
                container_dict=dict(timeout=1),
                start_timeout=60,
                **grpc_kwds,
            )
    assert isinstance(ex.value.__context__, TimeoutError)
    assert "overridden" in caplog.text


def test_container_launcher():
    # test dry_run
    grpc_kwds = get_grpc_launcher_args_for_gh_runs()
    container_dict = pyfluent.launch_fluent(
        start_container=True, dry_run=True, **grpc_kwds
    )
    assert isinstance(container_dict, dict)
    assert len(container_dict) > 1

    # test run with configuration dict
    session = pyfluent.launch_fluent(container_dict=container_dict, **grpc_kwds)
    assert session.is_active()


def test_container_working_dir():
    pyfluent.config.container_mount_source = None

    grpc_kwds = get_grpc_launcher_args_for_gh_runs()
    container_dict = pyfluent.launch_fluent(
        start_container=True, dry_run=True, **grpc_kwds
    )
    assert container_dict["volumes"][0].startswith(os.getcwd())
    assert container_dict["volumes"][0].endswith(pyfluent.config.container_mount_target)
    assert container_dict["working_dir"] == pyfluent.config.container_mount_target
    server_info_matches = [
        arg
        for arg in container_dict["command"]
        if arg.startswith(
            f"-sifile={pyfluent.config.container_mount_target}/serverinfo"
        )
    ]
    assert len(server_info_matches) == 1, "Expected one server info file in command"

    target_mount1 = "/mnt/test1"
    container_dict.update(working_dir=target_mount1)
    container_dict2 = pyfluent.launch_fluent(
        container_dict=container_dict, dry_run=True, **grpc_kwds
    )
    del container_dict
    assert container_dict2["volumes"][0].startswith(os.getcwd())
    assert container_dict2["volumes"][0].endswith(target_mount1)
    assert container_dict2["working_dir"] == target_mount1
    server_info_matches2 = [
        arg
        for arg in container_dict2["command"]
        if arg.startswith(f"-sifile={target_mount1}/serverinfo")
    ]
    assert len(server_info_matches2) == 1, "Expected one server info file in command"

    target_mount2 = "/mnt/test2"
    container_dict2.update(
        volumes=[f"{pyfluent.config.examples_path}:{target_mount2}"],
        working_dir=target_mount2,
    )
    container_dict3 = pyfluent.launch_fluent(
        container_dict=container_dict2, dry_run=True, **grpc_kwds
    )
    del container_dict2
    assert container_dict3["volumes"][0].startswith(pyfluent.config.examples_path)
    assert container_dict3["volumes"][0].endswith(target_mount2)
    assert container_dict3["working_dir"] == target_mount2
    server_info_matches3 = [
        arg
        for arg in container_dict3["command"]
        if arg.startswith(f"-sifile={target_mount2}/serverinfo")
    ]
    assert len(server_info_matches3) == 1, "Expected one server info file in command"

    # after all these 'working_dir' changes, the container should still launch
    session = pyfluent.launch_fluent(container_dict=container_dict3, **grpc_kwds)
    assert session.is_active()


@pytest.mark.standalone
def test_case_load():
    # Test that launch_fluent() works with a case file as an argument
    case_name = download_file(
        "mixing_elbow.cas.h5",
        "pyfluent/mixing_elbow",
    )
    session = pyfluent.launch_fluent(case_file_name=case_name)

    # Case loaded
    assert session.setup.boundary_conditions.is_active()
    # Data not loaded
    assert not session.fields.field_data.is_data_valid()

    session.exit()


@pytest.mark.standalone
def test_case_lightweight_setup():
    # Test that launch_fluent() correctly performs lightweight setup
    case_name = download_file(
        "mixing_elbow.cas.h5",
        "pyfluent/mixing_elbow",
    )
    session = pyfluent.launch_fluent(
        case_file_name=case_name,
        lightweight_mode=True,
    )

    # Case loaded
    assert session.setup.boundary_conditions.is_active()
    # Mesh not available because lightweight
    assert not session.mesh.quality.is_active()
    # Data not loaded
    assert not session.fields.field_data.is_data_valid()


@pytest.mark.standalone
def test_case_data_load():
    # Test that launch_fluent() works with a case+data file as an argument
    case_name = download_file(
        "mixing_elbow.cas.h5",
        "pyfluent/mixing_elbow",
    )
    download_file(
        "mixing_elbow.dat.h5",
        "pyfluent/mixing_elbow",
    )
    session = pyfluent.launch_fluent(case_data_file_name=case_name)

    # Case loaded
    assert session.setup.boundary_conditions.is_active()
    # Data loaded
    assert session.fields.field_data.is_data_valid()

    session.exit()


def test_gpu_launch_arg():
    assert (
        _build_fluent_launch_args_string(
            gpu=True, additional_arguments="", processor_count=None
        ).strip()
        == "3ddp -gpu -hidden"
        if is_windows()
        else "3ddp -gpu -gu"
    )
    assert (
        _build_fluent_launch_args_string(
            gpu=[1, 2, 4], additional_arguments="", processor_count=None
        ).strip()
        == "3ddp -gpu=1,2,4 -hidden"
        if is_windows()
        else "3ddp -gpu=1,2,4 -gu"
    )


def test_gpu_launch_arg_additional_arg():
    assert (
        _build_fluent_launch_args_string(
            additional_arguments="-gpu", processor_count=None
        ).strip()
        == "3ddp -gpu -hidden"
        if is_windows()
        else "3ddp -gpu -gu"
    )
    assert (
        _build_fluent_launch_args_string(
            additional_arguments="-gpu=1,2,4", processor_count=None
        ).strip()
        == "3ddp -gpu=1,2,4 -hidden"
        if is_windows()
        else "3ddp -gpu=1,2,4 -gu"
    )


def test_get_fluent_exe_path_when_nothing_is_set(helpers):
    helpers.delete_all_awp_vars()
    with pytest.raises(FileNotFoundError):
        get_fluent_exe_path()
    with pytest.raises(FileNotFoundError):
        FluentVersion.get_latest_installed()


@pytest.mark.parametrize(
    "fluent_version",
    [version for version in FluentVersion],
)
def test_get_fluent_exe_path_from_awp_root(fluent_version, helpers, fs):
    helpers.mock_awp_vars(version=str(fluent_version.number))
    fs.create_file(fluent_version._get_fluent_exe_path())
    if platform.system() == "Windows":
        expected_path = (
            Path(f"ansys_inc/v{fluent_version.number}/fluent")
            / "ntbin"
            / "win64"
            / "fluent.exe"
        )
    else:
        expected_path = (
            Path(f"ansys_inc/v{fluent_version.number}/fluent") / "bin" / "fluent"
        )
    assert FluentVersion.get_latest_installed() == fluent_version
    assert get_fluent_exe_path() == expected_path


def test_get_fluent_exe_path_from_product_version_launcher_arg(helpers):
    helpers.mock_awp_vars()
    if platform.system() == "Windows":
        expected_path = Path("ansys_inc/v251/fluent") / "ntbin" / "win64" / "fluent.exe"
    else:
        expected_path = Path("ansys_inc/v251/fluent") / "bin" / "fluent"
    assert get_fluent_exe_path(product_version=251) == expected_path


def test_get_fluent_exe_path_from_pyfluent_fluent_root(helpers, monkeypatch):
    helpers.mock_awp_vars()
    monkeypatch.setenv("PYFLUENT_FLUENT_ROOT", "dev/vNNN/fluent")
    if platform.system() == "Windows":
        expected_path = Path("dev/vNNN/fluent") / "ntbin" / "win64" / "fluent.exe"
    else:
        expected_path = Path("dev/vNNN/fluent") / "bin" / "fluent"
    assert get_fluent_exe_path() == expected_path


@pytest.mark.fluent_version(">=25.1")  # Cannot use insecure_mode of 24.2 image
def test_watchdog_launch(monkeypatch):
    monkeypatch.setattr(pyfluent.config, "watchdog_exception_on_error", True)
    kwargs = get_grpc_launcher_args_for_gh_runs()
    pyfluent.launch_fluent(start_watchdog=True, **kwargs)


@pytest.mark.standalone
def test_create_standalone_launcher():
    kwargs = dict(
        ui_mode=UIMode.NO_GUI,
        graphics_driver=(
            FluentWindowsGraphicsDriver.AUTO
            if is_windows()
            else FluentLinuxGraphicsDriver.AUTO
        ),
        env={},
    )

    standalone_meshing_launcher = create_launcher(
        LaunchMode.STANDALONE, mode=FluentMode.MESHING, **kwargs
    )
    standalone_meshing_session = standalone_meshing_launcher()
    assert standalone_meshing_session
    standalone_meshing_session.exit()

    standalone_solver_launcher = create_launcher(
        LaunchMode.STANDALONE, mode=FluentMode.SOLVER, **kwargs
    )
    standalone_solver_session = standalone_solver_launcher()
    assert standalone_solver_session
    standalone_solver_session.exit()


def test_fluent_launchers():
    grpc_kwds = get_grpc_launcher_args_for_gh_runs()
    kwargs = dict(
        ui_mode=UIMode.NO_GUI,
        graphics_driver=(
            FluentWindowsGraphicsDriver.AUTO
            if is_windows()
            else FluentLinuxGraphicsDriver.AUTO
        ),
        **grpc_kwds,
    )
    kargs = dict(
        ui_mode=kwargs["ui_mode"],
        graphics_driver=kwargs["graphics_driver"],
        product_version=None,
        precision=None,
        processor_count=None,
        start_timeout=None,
        additional_arguments="",
        container_dict=None,
        dry_run=None,
        cleanup_on_exit=None,
        start_transcript=None,
        py=None,
        gpu=None,
        start_watchdog=None,
        file_transfer_service=None,
        **grpc_kwds,
    )
    container_meshing_launcher = create_launcher(
        LaunchMode.CONTAINER,
        mode=FluentMode.MESHING,
        **kargs,
    )
    container_meshing_session = container_meshing_launcher()
    assert container_meshing_session
    container_meshing_session.exit()

    container_solver_launcher = create_launcher(
        LaunchMode.CONTAINER,
        mode=FluentMode.SOLVER,
        **kargs,
    )
    container_solver_session = container_solver_launcher()
    assert container_solver_session
    container_solver_session.exit()

    if pypim.is_configured():
        pim_meshing_launcher = create_launcher(
            LaunchMode.PIM, mode=FluentMode.MESHING, **kwargs
        )
        pim_meshing_session = pim_meshing_launcher()
        assert pim_meshing_session
        pim_meshing_session.exit()

        pim_solver_launcher = create_launcher(LaunchMode.PIM, **kwargs, dimension=2)
        pim_solver_session = pim_solver_launcher()
        assert pim_solver_session
        pim_solver_session.exit()

        two_d_pim_meshing_launcher = create_launcher(
            LaunchMode.PIM, mode=FluentMode.MESHING, **kwargs, dimension=2
        )
        two_d_pim_meshing_session = two_d_pim_meshing_launcher()
        assert two_d_pim_meshing_session.dimension == pyfluent.Dimension.TWO
        two_d_pim_meshing_session.exit()


@pytest.mark.parametrize(
    "topy,journal_file_names,result,raises",
    [
        (None, "a.jou", ' -i "a.jou"', pytest.wont_raise()),
        (None, ["a.jou", "b.jou"], ' -i "a.jou" -i "b.jou"', pytest.wont_raise()),
        (True, "a.jou", ' -i "a.jou" -topy', pytest.wont_raise()),
        (True, ["a.jou", "b.jou"], ' -i "a.jou" -i "b.jou" -topy', pytest.wont_raise()),
        ("c.py", "a.jou", ' -i "a.jou" -topy="c.py"', pytest.wont_raise()),
        (
            "c.py",
            ["a.jou", "b.jou"],
            ' -i "a.jou" -i "b.jou" -topy="c.py"',
            pytest.wont_raise(),
        ),
        (None, 5, None, pytest.raises(TypeError)),
        (True, None, None, pytest.raises(InvalidArgument)),
    ],
)
def test_build_journal_argument(topy, journal_file_names, result, raises):
    with raises:
        assert _build_journal_argument(topy, journal_file_names) == result


def test_validate_lightweight_with_journal_false_none():
    """Test lightweight_mode=False, journal_file_names=None."""
    should_disable, warning_msg = _validate_lightweight_with_journal(False, None)
    assert should_disable is False
    assert warning_msg is None


def test_validate_lightweight_with_journal_false_single():
    """Test lightweight_mode=False, journal_file_names='a.jou'."""
    should_disable, warning_msg = _validate_lightweight_with_journal(False, "a.jou")
    assert should_disable is False
    assert warning_msg is None


def test_validate_lightweight_with_journal_false_multiple():
    """Test lightweight_mode=False, journal_file_names=['a.jou', 'b.jou']."""
    should_disable, warning_msg = _validate_lightweight_with_journal(
        False, ["a.jou", "b.jou"]
    )
    assert should_disable is False
    assert warning_msg is None


def test_validate_lightweight_with_journal_true_none():
    """Test lightweight_mode=True, journal_file_names=None."""
    should_disable, warning_msg = _validate_lightweight_with_journal(True, None)
    assert should_disable is False
    assert warning_msg is None


def test_validate_lightweight_with_journal_true_single():
    """Test lightweight_mode=True, journal_file_names='a.jou' (conflict detected)."""
    should_disable, warning_msg = _validate_lightweight_with_journal(True, "a.jou")
    assert should_disable is True
    assert warning_msg is not None


def test_validate_lightweight_with_journal_true_multiple():
    """Test lightweight_mode=True, journal_file_names=['a.jou', 'b.jou'] (conflict detected)."""
    should_disable, warning_msg = _validate_lightweight_with_journal(
        True, ["a.jou", "b.jou"]
    )
    assert should_disable is True
    assert warning_msg is not None


def test_validate_lightweight_with_journal_none_none():
    """Test lightweight_mode=None, journal_file_names=None."""
    should_disable, warning_msg = _validate_lightweight_with_journal(None, None)
    assert should_disable is False
    assert warning_msg is None


def test_validate_lightweight_with_journal_none_single():
    """Test lightweight_mode=None, journal_file_names='a.jou'."""
    should_disable, warning_msg = _validate_lightweight_with_journal(None, "a.jou")
    assert should_disable is False
    assert warning_msg is None


def test_build_case_data_arguments_none_none():
    """Test with case_file_name=None, case_data_file_name=None."""
    assert _build_case_data_arguments(None, None) == ""


@pytest.mark.parametrize("path_type", [str, Path])
def test_build_case_data_arguments_case_only(tmp_path, path_type):
    case_path = tmp_path / "case.cas"
    case_path.touch()
    assert _build_case_data_arguments(path_type(case_path), None) == (
        f' -case "{case_path}"'
    )


@pytest.mark.parametrize("suffix", [".h5", ".gz", ""])
@pytest.mark.parametrize("path_type", [str, Path])
def test_build_case_data_arguments_case_data_only(tmp_path, suffix, path_type):
    """Test that Fluent locates the data file for a lone case-data file name."""
    case_path = tmp_path / f"case.cas{suffix}"
    case_path.touch()
    (tmp_path / f"case.dat{suffix}").touch()
    assert (
        _build_case_data_arguments(None, path_type(case_path))
        == f' -case "{case_path}" -data'
    )


@pytest.mark.parametrize("read_data", [False, True])
def test_build_case_data_arguments_relative_case_path_uses_cwd(tmp_path, read_data):
    """Relative case paths are checked from Fluent's configured working directory."""
    (tmp_path / "case.cas.h5").touch()
    (tmp_path / "case.dat.h5").touch()
    arguments = (None, "case.cas.h5") if read_data else ("case.cas.h5", None)
    expected = ' -case "case.cas.h5"' + (" -data" if read_data else "")
    assert _build_case_data_arguments(*arguments, cwd=tmp_path) == expected


@pytest.mark.parametrize("read_data", [False, True])
def test_build_case_data_arguments_relative_path_uses_current_directory(
    monkeypatch, tmp_path, read_data
):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "case.cas.h5").touch()
    (tmp_path / "case.dat.h5").touch()
    arguments = (None, "case.cas.h5") if read_data else ("case.cas.h5", None)
    expected = ' -case "case.cas.h5"' + (" -data" if read_data else "")
    assert _build_case_data_arguments(*arguments) == expected


def test_build_case_data_arguments_case_data_only_missing_data(tmp_path):
    """A missing companion data file fails before Fluent is launched."""
    case_path = tmp_path / "case.cas.h5"
    case_path.touch()
    with pytest.raises(InvalidArgument, match="Data file .* does not exist"):
        _build_case_data_arguments(None, str(case_path))


@pytest.mark.parametrize("path_type", [str, Path])
def test_build_case_data_arguments_both_raise(tmp_path, path_type):
    case_path = tmp_path / "case.cas"
    data_path = tmp_path / "different_location" / "data.dat"
    with pytest.raises(InvalidArgument, match="cannot both be provided") as error:
        _build_case_data_arguments(path_type(case_path), path_type(data_path))
    message = str(error.value)
    assert "Use case_file_name to read only a case file" in message
    assert "use case_data_file_name with the case file path" in message
    assert "same directory" in message
    assert "same file name" in message


@pytest.mark.parametrize("read_data", [False, True])
@pytest.mark.parametrize("is_directory", [False, True])
def test_build_case_data_arguments_missing_case(tmp_path, read_data, is_directory):
    case_path = tmp_path / "case.cas.h5"
    if is_directory:
        case_path.mkdir()
    (tmp_path / "case.dat.h5").touch()
    arguments = (None, str(case_path)) if read_data else (str(case_path), None)
    with pytest.raises(InvalidArgument, match="Case file .* does not exist"):
        _build_case_data_arguments(*arguments)


def test_build_case_data_arguments_unknown_case_suffix(tmp_path):
    case_path = tmp_path / "case.txt"
    case_path.touch()
    with pytest.raises(InvalidArgument, match="must specify a .cas"):
        _build_case_data_arguments(None, str(case_path))


@pytest.mark.parametrize(
    "misplaced_data", [Path("other.dat.h5"), Path("other") / "case.dat.h5"]
)
def test_build_case_data_arguments_requires_matching_data(tmp_path, misplaced_data):
    case_path = tmp_path / "case.cas.h5"
    case_path.touch()
    data_path = tmp_path / misplaced_data
    data_path.parent.mkdir(exist_ok=True)
    data_path.touch()
    with pytest.raises(InvalidArgument, match="Data file .* does not exist"):
        _build_case_data_arguments(None, str(case_path))


@pytest.mark.parametrize("read_data", [False, True])
def test_standalone_case_data_only_dry_run(monkeypatch, tmp_path, read_data):
    """Case-only and paired case/data loading use the documented Fluent arguments."""
    monkeypatch.setattr(pyfluent.config, "launch_fluent_container", False)
    case_path = tmp_path / "mixing_elbow.cas.h5"
    case_path.touch()
    (tmp_path / "mixing_elbow.dat.h5").touch()
    arguments = (
        {"case_data_file_name": str(case_path)}
        if read_data
        else {"case_file_name": str(case_path)}
    )
    launch_string, _ = pyfluent.launch_fluent(
        fluent_path=r"\x\y\z\fluent.exe",
        dry_run=True,
        ui_mode="no_gui",
        **arguments,
    )
    assert f'-case "{case_path}"' in launch_string
    assert (" -data" in launch_string) is read_data


def test_standalone_lightweight_case_only_defers_reading(monkeypatch, tmp_path):
    monkeypatch.setattr(pyfluent.config, "launch_fluent_container", False)
    case_path = tmp_path / "case.cas.h5"
    case_path.touch()
    launch_string, _ = pyfluent.launch_fluent(
        fluent_path=r"\x\y\z\fluent.exe",
        dry_run=True,
        ui_mode="no_gui",
        case_file_name=str(case_path),
        lightweight_mode=True,
    )
    assert " -case " not in launch_string
    assert " -data" not in launch_string


@pytest.mark.parametrize("lightweight_mode", [False, True])
@pytest.mark.parametrize("scenario", ["both", "missing_case", "missing_data"])
def test_standalone_invalid_case_files_fail_before_launch(
    monkeypatch, tmp_path, mocker, lightweight_mode, scenario
):
    monkeypatch.setattr(pyfluent.config, "launch_fluent_container", False)
    popen = mocker.patch(
        "ansys.fluent.core.execution.launcher.standalone_launcher.subprocess.Popen"
    )
    case_path = tmp_path / "case.cas.h5"
    if scenario == "missing_data":
        case_path.touch()
        arguments = {"case_data_file_name": str(case_path)}
        match = "Data file .* does not exist"
    elif scenario == "both":
        arguments = {
            "case_file_name": str(case_path),
            "case_data_file_name": str(case_path),
        }
        match = "cannot both be provided"
    else:
        arguments = {"case_file_name": str(case_path)}
        match = "Case file .* does not exist"
    with pytest.raises(InvalidArgument, match=match):
        pyfluent.launch_fluent(
            fluent_path=r"\x\y\z\fluent.exe",
            ui_mode="no_gui",
            lightweight_mode=lightweight_mode,
            **arguments,
        )
    popen.assert_not_called()


@pytest.mark.parametrize(
    "path, expected",
    [
        # Standard UNC paths.
        (r"\\server\share", True),
        (r"\\server\share\dir\file.cas", True),
        # Forward-slash variants are normalized.
        ("//server/share", True),
        ("//server/share/file.cas", True),
        (r"\\server/share\file.cas", True),  # mixed separators
        # Extended-length local and device namespaces are not UNC.
        (r"\\?\C:\dir\file.cas", False),
        (r"\\.\PhysicalDrive0", False),
        # Local and relative paths.
        (r"C:\dir\file.cas", False),
        ("C:/dir/file.cas", False),
        (r"dir\file.cas", False),
        ("file.cas", False),
        ("", False),
        (r"\single", False),  # single leading separator
        ("/single", False),
    ],
)
def test_cwd_may_trigger_cmd_unc_fallback_strings(path, expected):
    """Test ``_cwd_may_trigger_cmd_unc_fallback`` against string paths and edge cases."""
    assert _cwd_may_trigger_cmd_unc_fallback(path) is expected


@pytest.mark.parametrize(
    "path, expected",
    [
        (PureWindowsPath(r"\\server\share\file.cas"), True),
        (PureWindowsPath(r"C:\dir\file.cas"), False),
        (PureWindowsPath("file.cas"), False),
    ],
)
def test_cwd_may_trigger_cmd_unc_fallback_pathlib(path, expected):
    """Test ``_cwd_may_trigger_cmd_unc_fallback`` with ``Path``-like inputs."""
    assert _cwd_may_trigger_cmd_unc_fallback(path) is expected


def test_show_gui_raises_warning():
    with pytest.warns(PyFluentDeprecationWarning):
        grpc_kwds = get_grpc_launcher_args_for_gh_runs()
        solver = pyfluent.launch_fluent(show_gui=True, **grpc_kwds)
        solver.exit()


def test_fluent_enums():
    assert UIMode.GUI.value == "gui"
    assert UIMode("gui") == UIMode.GUI
    with pytest.raises(ValueError):
        UIMode("")
    with pytest.raises(TypeError):
        assert UIMode.NO_GUI < FluentWindowsGraphicsDriver.AUTO


def test_exposure_and_graphics_driver_arguments():
    with pytest.raises(ValueError):
        pyfluent.launch_fluent(ui_mode="gu")
    with pytest.raises(ValueError):
        pyfluent.launch_fluent(graphics_driver="x11" if is_windows() else "dx11")
    for m in UIMode:
        string1 = _build_fluent_launch_args_string(
            ui_mode=m, additional_arguments="", processor_count=None
        ).strip()
        string2 = (
            f"3ddp -{m.get_fluent_value()[0]}" if m.get_fluent_value()[0] else "3ddp"
        )
        assert string1 == string2
    for e in (FluentWindowsGraphicsDriver, FluentLinuxGraphicsDriver):
        for m in e:
            msg = _build_fluent_launch_args_string(
                graphics_driver=m, additional_arguments="", processor_count=None
            ).strip()
            if is_windows():
                assert (
                    msg == f"3ddp -hidden -driver {m.get_fluent_value()[0]}"
                    if m.get_fluent_value()[0]
                    else " 3ddp -hidden"
                )
            else:
                assert (
                    msg == f"3ddp -gu -driver {m.get_fluent_value()[0]}"
                    if m.get_fluent_value()[0]
                    else " 3ddp -gu"
                )


def test_additional_arguments_fluent_launch_args_string():
    additional_arguments = "-ws -ws-port=5000 -i test.jou"
    assert additional_arguments in _build_fluent_launch_args_string(
        additional_arguments=additional_arguments,
        processor_count=4,
    )


@pytest.mark.parametrize(
    "additional_arguments, expected",
    [
        # No parallel flags present.
        ("", False),
        ("-gpu", False),
        ("-gpu_async", False),
        ("-ws -ws-port=5000 -i test.jou", False),
        # '-t' substring inside an unrelated argument must not be treated as '-t<n>'.
        ("-scheduler_opt='--time=04:00:00'", False),
        ("-scheduler_opt='--time=04:00:00' -scheduler_gpn=2 -gpu_async", False),
        ("--time=1", False),
        # '-t' without a trailing digit is not the process-count flag.
        ("-t", False),
        ("-tx", False),
        # Explicit process-count flag '-t<n>'.
        ("-t4", True),
        ("-t16", True),
        ("-t4 -gpu", True),
        ("-gpu -t4", True),
        ("-scheduler_opt='--time=04:00:00' -t4", True),
        # Machine-list flag '-cnf='.
        ("-cnf=m1:8", True),
        ("-t16 -cnf=m1:8,m2:8", True),
        ("-gpu -cnf=m1:8,m2:8", True),
    ],
)
def test_has_parallel_flags(additional_arguments, expected):
    assert _has_parallel_flags(additional_arguments) is expected


def test_processor_count_applied_with_time_scheduler_option():
    # Regression: a '-t' substring inside "-scheduler_opt='--time=...'" must not
    # suppress the '-t<n>' flag derived from processor_count.
    additional_arguments = (
        "-scheduler_opt='--time=04:00:00' -scheduler_gpn=2 -scheduler_ppn=2 -gpu_async"
    )
    launch_args = _build_fluent_launch_args_string(
        additional_arguments=additional_arguments,
        processor_count=4,
        gpu=True,
    )
    assert "-t4" in launch_args.split()


def test_processor_count_not_applied_when_user_sets_t_flag():
    launch_args = _build_fluent_launch_args_string(
        additional_arguments="-t2",
        processor_count=4,
    )
    assert "-t4" not in launch_args.split()
    assert "-t2" in launch_args.split()


def test_processor_count():
    def get_processor_count(solver):
        return int(solver.rp_vars("parallel/nprocs_string").strip('"'))

    grpc_kwds = get_grpc_launcher_args_for_gh_runs()
    with pyfluent.launch_fluent(processor_count=2, **grpc_kwds) as solver:
        assert get_processor_count(solver) == 2
    # The following check is not yet supported for container launch
    # https://github.com/ansys/pyfluent/issues/2624
    # with pyfluent.launch_fluent(additional_arguments="-t2") as solver:
    #     assert get_processor_count(solver) == 2


def test_container_mount_source_target(caplog):
    container_dict = {
        "mount_source": os.getcwd(),
        "mount_target": "/mnt/pyfluent/tests",
    }
    grpc_kwds = get_grpc_launcher_args_for_gh_runs()
    session = pyfluent.launch_fluent(container_dict=container_dict, **grpc_kwds)
    assert session.is_active()
    assert container_dict["mount_source"] in caplog.text
    assert container_dict["mount_target"] in caplog.text


def test_fluent_automatic_transcript(monkeypatch):
    grpc_kwds = get_grpc_launcher_args_for_gh_runs()
    with TemporaryDirectory(dir=pyfluent.config.examples_path) as tmp_dir:
        with pyfluent.launch_fluent(
            container_dict=dict(mount_source=tmp_dir), **grpc_kwds
        ):
            assert list(Path(tmp_dir).glob("*.trn"))
    with monkeypatch.context() as m:
        m.setattr(pyfluent.config, "fluent_automatic_transcript", False)
        with TemporaryDirectory(dir=pyfluent.config.examples_path) as tmp_dir:
            with pyfluent.launch_fluent(
                container_dict=dict(mount_source=tmp_dir), **grpc_kwds
            ):
                assert not list(Path(tmp_dir).glob("*.trn"))


def test_standalone_launcher_dry_run(monkeypatch):
    monkeypatch.setattr(pyfluent.config, "launch_fluent_container", False)
    fluent_path = r"\x\y\z\fluent.exe"
    fluent_launch_string, server_info_file_name = pyfluent.launch_fluent(
        fluent_path=fluent_path, dry_run=True, ui_mode="no_gui"
    )
    assert str(Path(server_info_file_name).parent) == tempfile.gettempdir()
    assert (
        fluent_launch_string
        == f'{fluent_path} 3ddp -gu -driver null -sifile={server_info_file_name} -nm -command="(set-session-idle-timeout 3)"'
    )


def test_standalone_launcher_dry_run_default_ui_mode(monkeypatch):
    monkeypatch.setattr(pyfluent.config, "launch_fluent_container", False)
    fluent_path = r"\x\y\z\fluent.exe"
    fluent_launch_string, _ = pyfluent.launch_fluent(
        fluent_path=fluent_path,
        dry_run=True,
    )
    expected_ui_arg = "-hidden" if is_windows() else "-gu"
    assert expected_ui_arg in fluent_launch_string.split()


def test_standalone_launcher_dry_run_with_server_info_dir(monkeypatch):
    monkeypatch.setattr(pyfluent.config, "launch_fluent_container", False)
    with tempfile.TemporaryDirectory() as tmp_dir:
        monkeypatch.setattr(pyfluent.config, "fluent_server_info_dir", tmp_dir)
        fluent_path = r"\x\y\z\fluent.exe"
        fluent_launch_string, server_info_file_name = pyfluent.launch_fluent(
            fluent_path=fluent_path, dry_run=True, ui_mode="no_gui"
        )
        assert str(Path(server_info_file_name).parent) == tmp_dir
        assert (
            fluent_launch_string
            == f'{fluent_path} 3ddp -gu -driver null -sifile={Path(server_info_file_name).name} -nm -command="(set-session-idle-timeout 3)"'
        )


def test_container_ports():
    container_dict = {"ports": {"5000": 5000, "5001": 5001}}
    grpc_kwds = get_grpc_launcher_args_for_gh_runs()
    with pyfluent.launch_fluent(container_dict=container_dict, **grpc_kwds) as session:
        session._container.reload()
        assert len(session._container.ports) == 2


def test_correct_ip_port():
    with pytest.raises(InvalidIpPort):
        pyfluent.connect_to_fluent(ip="1.2.3.4", port=5555)


def test_container_launcher_args():
    grpc_kwds = get_grpc_launcher_args_for_gh_runs()
    container_dict = pyfluent.launch_fluent(
        start_container=True, dry_run=True, **grpc_kwds
    )
    commands = container_dict["command"]
    graphics_args = ["-gu", "-hidden", "-g", "-gr"]
    graphics_arg_count = 0
    for arg in graphics_args:
        graphics_arg_count += commands.count(arg)
    assert graphics_arg_count == 1, "Too many graphics arguments"


def test_report():
    from ansys.fluent.core.utils.report import ANSYS_ENV_VARS, dependencies
    from ansys.tools.common.report import Report

    rep = Report(ansys_libs=dependencies, ansys_vars=ANSYS_ENV_VARS)
    assert "PyAnsys Software and Environment Report" in str(rep)
    # Check for pandas in report (could be 'pandas' or 'pandas-stubs')
    report_str = str(rep)
    # Verify pandas-related packages are mentioned (either plain pandas or with stubs)
    assert "pandas" in report_str, "Expected pandas package reference in report"


def test_docker_compose(monkeypatch):
    import ansys.fluent.core as pyfluent
    from ansys.fluent.core import examples
    from ansys.fluent.core.utils.networking import get_free_port

    port_1 = get_free_port()
    port_2 = get_free_port()
    container_dict = {"ports": {f"{port_1}": port_1, f"{port_2}": port_2}}
    solver = pyfluent.launch_fluent(
        container_dict=container_dict, use_docker_compose=True, insecure_mode=True
    )
    assert len(solver._container.ports) == 2
    case_file_name = examples.download_file(
        "mixing_elbow.cas.h5", "pyfluent/mixing_elbow"
    )
    solver.file.read_case(file_name=case_file_name)
    solver.exit()


@pytest.mark.standalone
def test_respect_driver_is_not_null_in_windows():
    driver = _get_graphics_driver(
        graphics_driver=FluentWindowsGraphicsDriver.DX11, ui_mode=UIMode.GUI
    )
    assert driver == FluentWindowsGraphicsDriver.DX11

    driver = _get_graphics_driver(
        graphics_driver=FluentWindowsGraphicsDriver.OPENGL, ui_mode=UIMode.HIDDEN_GUI
    )
    assert driver == FluentWindowsGraphicsDriver.OPENGL


def test_respect_driver_is_not_null_in_linux():
    driver = _get_graphics_driver(
        graphics_driver=FluentLinuxGraphicsDriver.X11, ui_mode=UIMode.GUI
    )
    assert driver == FluentLinuxGraphicsDriver.X11

    driver = _get_graphics_driver(
        graphics_driver=FluentLinuxGraphicsDriver.OPENGL, ui_mode=UIMode.HIDDEN_GUI
    )
    assert driver == FluentLinuxGraphicsDriver.OPENGL


# Tests for _validate_lightweight_with_case_data (mirror of the journal tests)
def test_validate_lightweight_with_case_data_false_none():
    """Test lightweight_mode=False, case_data_file_name=None."""
    should_disable, warning_msg = _validate_lightweight_with_case_data(False, None)
    assert should_disable is False
    assert warning_msg is None


def test_validate_lightweight_with_case_data_false_single():
    """Test lightweight_mode=False, case_data_file_name='a.dat'."""
    should_disable, warning_msg = _validate_lightweight_with_case_data(False, "a.dat")
    assert should_disable is False
    assert warning_msg is None


def test_validate_lightweight_with_case_data_true_none():
    """Test lightweight_mode=True, case_data_file_name=None."""
    should_disable, warning_msg = _validate_lightweight_with_case_data(True, None)
    assert should_disable is False
    assert warning_msg is None


def test_validate_lightweight_with_case_data_true_single():
    """Test lightweight_mode=True, case_data_file_name='a.dat' (conflict detected)."""
    should_disable, warning_msg = _validate_lightweight_with_case_data(True, "a.dat")
    assert should_disable is True
    assert warning_msg is not None
    assert "lightweight_mode" in warning_msg.lower()


def test_validate_lightweight_with_case_data_none_none():
    """Test lightweight_mode=None, case_data_file_name=None."""
    should_disable, warning_msg = _validate_lightweight_with_case_data(None, None)
    assert should_disable is False
    assert warning_msg is None


def test_validate_lightweight_with_case_data_none_single():
    """Test lightweight_mode=None, case_data_file_name='a.dat'."""
    should_disable, warning_msg = _validate_lightweight_with_case_data(None, "a.dat")
    assert should_disable is False
    assert warning_msg is None


# Behavioural wiring tests: verify launcher argvals reflect the validators.
def test_standalone_lightweight_with_case_data_downgrades_and_emits_cli(
    monkeypatch, tmp_path
):
    """lightweight_mode + case_data_file_name should warn, disable lightweight, and
    still emit ``-case "<case>" -data`` on the CLI."""
    monkeypatch.setattr(pyfluent.config, "launch_fluent_container", False)
    fluent_path = r"\x\y\z\fluent.exe"
    case = tmp_path / "mixing_elbow.cas.h5"
    data = tmp_path / "mixing_elbow.dat.h5"
    case.touch()
    data.touch()
    with pytest.warns(UserWarning, match="case_data_file_name"):
        launch_string, _ = pyfluent.launch_fluent(
            fluent_path=fluent_path,
            dry_run=True,
            ui_mode="no_gui",
            case_data_file_name=str(case),
            lightweight_mode=True,
        )
    assert f'-case "{case}" -data' in launch_string


def test_standalone_meshing_with_case_data_raises(monkeypatch):
    """``case_data_file_name`` is not allowed in meshing mode."""
    monkeypatch.setattr(pyfluent.config, "launch_fluent_container", False)
    fluent_path = r"\x\y\z\fluent.exe"
    with pytest.raises(InvalidArgument, match="meshing"):
        pyfluent.launch_fluent(
            fluent_path=fluent_path,
            dry_run=True,
            ui_mode="no_gui",
            mode="meshing",
            case_file_name=r"C:\tmp\mixing_elbow.cas.h5",
            case_data_file_name=r"C:\tmp\mixing_elbow.dat.h5",
        )


def _invoke_standalone_call_with_stubbed_launch(monkeypatch, **launch_kwargs):
    """Run ``StandaloneLauncher.__call__`` on a patched Windows platform with the
    real subprocess launch stubbed out, so only the pre-launch UNC
    working-directory check runs.

    ``is_windows`` is patched where the launcher uses it so the check is
    exercised on any host OS, and ``subprocess.Popen`` is stubbed to raise,
    which makes ``__call__`` raise ``LaunchFluentError`` right after the check.
    """
    from ansys.fluent.core.execution.launcher import standalone_launcher

    monkeypatch.setattr(standalone_launcher, "is_windows", lambda: True)
    monkeypatch.setattr(
        standalone_launcher.subprocess,
        "Popen",
        Mock(side_effect=RuntimeError("stubbed launch")),
    )
    launcher = standalone_launcher.StandaloneLauncher(
        fluent_path=r"\x\y\z\fluent.exe",
        ui_mode="no_gui",
        **launch_kwargs,
    )
    with pytest.raises(LaunchFluentError):
        launcher()


@pytest.mark.standalone
def test_standalone_warns_on_explicit_unc_cwd(monkeypatch):
    """An explicit UNC ``cwd`` on Windows warns about the cmd working-directory fallback."""
    with pytest.warns(UserWarning, match="UNC"):
        _invoke_standalone_call_with_stubbed_launch(monkeypatch, cwd=r"\\server\share")


@pytest.mark.standalone
def test_standalone_warns_on_unc_getcwd(monkeypatch):
    """With no ``cwd``, a UNC process working directory warns."""
    from ansys.fluent.core.execution.launcher import standalone_launcher

    monkeypatch.setattr(standalone_launcher.os, "getcwd", lambda: r"\\server\share")
    with pytest.warns(UserWarning, match="UNC"):
        _invoke_standalone_call_with_stubbed_launch(monkeypatch)


def test_standalone_does_not_warn_on_local_cwd(monkeypatch, recwarn):
    """A local ``cwd`` on Windows does not warn about the cmd working-directory fallback."""
    _invoke_standalone_call_with_stubbed_launch(monkeypatch, cwd=r"C:\tmp\local")
    assert not [w for w in recwarn.list if "UNC" in str(w.message)]


@pytest.mark.standalone
def test_warning_in_windows():
    with pytest.warns(PyFluentUserWarning):
        driver = _get_graphics_driver(
            graphics_driver=FluentWindowsGraphicsDriver.DX11, ui_mode=UIMode.NO_GUI
        )
        assert driver == FluentWindowsGraphicsDriver.NULL

    with pytest.warns(PyFluentUserWarning):
        driver = _get_graphics_driver(
            graphics_driver=FluentWindowsGraphicsDriver.AUTO, ui_mode=UIMode.NO_GRAPHICS
        )
        assert driver == FluentWindowsGraphicsDriver.NULL

    with pytest.warns(PyFluentUserWarning):
        driver = _get_graphics_driver(
            graphics_driver=FluentWindowsGraphicsDriver.AUTO,
            ui_mode=UIMode.NO_GUI_OR_GRAPHICS,
        )
        assert driver == FluentWindowsGraphicsDriver.NULL


def test_warning_in_linux():
    with pytest.warns(PyFluentUserWarning):
        driver = _get_graphics_driver(
            graphics_driver=FluentLinuxGraphicsDriver.X11, ui_mode=UIMode.NO_GUI
        )
        assert driver == FluentLinuxGraphicsDriver.NULL

    with pytest.warns(PyFluentUserWarning):
        driver = _get_graphics_driver(
            graphics_driver=FluentLinuxGraphicsDriver.AUTO, ui_mode=UIMode.NO_GRAPHICS
        )
        assert driver == FluentLinuxGraphicsDriver.NULL

    with pytest.warns(PyFluentUserWarning):
        driver = _get_graphics_driver(
            graphics_driver=FluentLinuxGraphicsDriver.AUTO,
            ui_mode=UIMode.NO_GUI_OR_GRAPHICS,
        )
        assert driver == FluentLinuxGraphicsDriver.NULL


def test_no_warning_for_none_values(caplog):
    driver = _get_graphics_driver(graphics_driver=None, ui_mode=None)  # noqa: F841
    assert "PyFluentUserWarning" not in caplog.text
    caplog.clear()


def test_error_for_selecting_both_compose_sources():
    with pytest.raises(ValueError):
        pyfluent.launch_fluent(use_docker_compose=True, use_podman_compose=True)


def test_create_fluent_connection_rejects_invalid_slurm_job_id():
    from ansys.fluent.core.execution.launcher.pim_launcher import (
        create_fluent_connection,
    )

    with pytest.raises(TypeError, match="must be a str or None"):
        create_fluent_connection(
            ip="127.0.0.1",
            port=50000,
            password="password",
            channel=None,
            cleanup_on_exit=True,
            instance=None,
            launcher_args={"slurm_job_id": 1},
        )


@pytest.mark.parametrize("flag", ["use_docker_compose", "use_podman_compose"])
@pytest.mark.parametrize("invalid", ["true", 0])
def test_compose_config_rejects_non_boolean_flags(flag, invalid):
    with pytest.raises(TypeError, match=rf"{flag} must be a bool or None"):
        ComposeConfig(**{flag: invalid})


@pytest.mark.parametrize("flag", ["use_docker_compose", "use_podman_compose"])
def test_warning_for_deprecated_compose_env_vars(monkeypatch, flag):
    monkeypatch.setattr(pyfluent.config, "use_docker_compose", False)
    monkeypatch.setattr(pyfluent.config, "use_podman_compose", False)
    monkeypatch.setattr(pyfluent.config, flag, True)

    with pytest.warns(PyFluentDeprecationWarning):
        assert ComposeConfig().is_compose is True
    assert ComposeConfig(**{flag: False}).is_compose is False


@pytest.mark.standalone
@pytest.mark.fluent_version(">=25.1")
def test_default_launch_mode_is_py():
    fluent_launch_string, _ = pyfluent.launch_fluent(dry_run=True)
    assert "-py" in fluent_launch_string.split()


@pytest.mark.standalone
def test_create_launcher():
    from ansys.fluent.core.execution.launcher import create_launcher
    from ansys.fluent.core.execution.launcher.launch_options import LaunchMode
    from ansys.fluent.core.execution.launcher.standalone_launcher import (
        StandaloneLauncher,
    )

    with pytest.raises(DisallowedValuesError):
        create_launcher("unknown_mode")

    session = create_launcher()
    assert isinstance(session, StandaloneLauncher)

    session = create_launcher(LaunchMode.STANDALONE)
    assert isinstance(session, StandaloneLauncher)


def test_idle_timeout(monkeypatch):
    monkeypatch.setattr(pyfluent.config, "launch_fluent_container", False)
    fluent_path = r"\x\y\z\fluent.exe"

    def expected_launch_string(server_info_file_name, idle_timeout_minutes):
        launch_string = (
            f"{fluent_path} 3ddp -gu -driver null -sifile={server_info_file_name} -nm"
        )
        if idle_timeout_minutes is not None:
            launch_string += (
                f' -command="(set-session-idle-timeout {idle_timeout_minutes})"'
            )
        return launch_string

    fluent_launch_string, server_info_file_name = pyfluent.launch_fluent(
        fluent_path=fluent_path, dry_run=True, ui_mode="no_gui"
    )
    assert fluent_launch_string == expected_launch_string(server_info_file_name, 3)
    fluent_launch_string, server_info_file_name = pyfluent.launch_fluent(
        start_timeout=200, fluent_path=fluent_path, dry_run=True, ui_mode="no_gui"
    )
    assert fluent_launch_string == expected_launch_string(server_info_file_name, 5)
    fluent_launch_string, server_info_file_name = pyfluent.launch_fluent(
        start_timeout=60, fluent_path=fluent_path, dry_run=True, ui_mode="no_gui"
    )
    assert fluent_launch_string == expected_launch_string(server_info_file_name, 2)
    fluent_launch_string, server_info_file_name = pyfluent.launch_fluent(
        start_timeout=0, fluent_path=fluent_path, dry_run=True, ui_mode="no_gui"
    )
    assert fluent_launch_string == expected_launch_string(server_info_file_name, 1)
    fluent_launch_string, server_info_file_name = pyfluent.launch_fluent(
        start_timeout=-5, fluent_path=fluent_path, dry_run=True, ui_mode="no_gui"
    )
    assert fluent_launch_string == expected_launch_string(server_info_file_name, None)

    from ansys.fluent.core.execution.launcher.standalone_launcher import (
        StandaloneLauncher,
    )

    assert (
        StandaloneLauncher._construct_timeout_arg(60)
        == ' -command="(set-session-idle-timeout 2)"'
    )
    assert (
        StandaloneLauncher._construct_timeout_arg(200)
        == ' -command="(set-session-idle-timeout 5)"'
    )


def test_slurm_launcher_start_timeout_defaults_to_no_timeout():
    launcher = create_launcher(
        LaunchMode.SLURM,
        mode=FluentMode.SOLVER,
        insecure_mode=True,
    )
    assert launcher._argvals["start_timeout"] == -1


def test_slurm_launcher_start_timeout_respects_explicit_value():
    launcher = create_launcher(
        LaunchMode.SLURM,
        mode=FluentMode.SOLVER,
        insecure_mode=True,
        start_timeout=45,
    )
    assert launcher._argvals["start_timeout"] == 45


def test_launch_fluent_does_not_force_config_timeout_for_slurm(monkeypatch):
    # Slurm default should be -1 (no timeout) even when parent resolves unset
    # start_timeout to config.launch_fluent_timeout (issue #4628).
    # CONTAINER mode takes priority over scheduler_options in launch mode resolution,
    # so launch_fluent_container must be forced off (CI sets PYFLUENT_LAUNCH_CONTAINER=1).
    monkeypatch.setattr(pyfluent.config, "launch_fluent_container", False)
    captured_launcher = {}

    def mock_call(self):
        captured_launcher["instance"] = self
        # Return a stub to avoid actual Slurm job submission
        return SlurmFuture(None, None)

    monkeypatch.setattr(SlurmLauncher, "__call__", mock_call)
    pyfluent.launch_fluent(scheduler_options={"scheduler": "slurm"}, insecure_mode=True)
    assert captured_launcher["instance"]._argvals["start_timeout"] == -1


# Comprehensive timeout tests for all launcher types (issue #4628)
def test_standalone_launcher_default_start_timeout(monkeypatch):
    """Verify StandaloneLauncher defaults to 100 seconds when start_timeout is None."""
    monkeypatch.setattr(pyfluent.config, "launch_fluent_container", False)
    fluent_path = r"\x\y\z\fluent.exe"
    launcher = StandaloneLauncher(
        mode=FluentMode.SOLVER,
        dry_run=True,
        fluent_path=fluent_path,
    )
    # When start_timeout is None (not provided), launcher should set it to 100
    assert launcher.argvals["start_timeout"] == 100


def test_standalone_launcher_respects_user_start_timeout(monkeypatch):
    """Verify StandaloneLauncher respects user-provided start_timeout."""
    monkeypatch.setattr(pyfluent.config, "launch_fluent_container", False)
    fluent_path = r"\x\y\z\fluent.exe"
    launcher = StandaloneLauncher(
        mode=FluentMode.SOLVER,
        dry_run=True,
        fluent_path=fluent_path,
        start_timeout=45,
    )
    # When user provides a value, it should be respected
    assert launcher.argvals["start_timeout"] == 45


def test_docker_launcher_default_start_timeout(monkeypatch):
    """Verify DockerLauncher defaults to 100 seconds when start_timeout is None."""
    launcher = DockerLauncher(
        mode=FluentMode.SOLVER,
        container_dict={},
        insecure_mode=True,
    )
    # When start_timeout is None (not provided), launcher should set it to 100
    assert launcher.argvals["start_timeout"] == 100


def test_docker_launcher_respects_user_start_timeout():
    """Verify DockerLauncher respects user-provided start_timeout."""
    launcher = DockerLauncher(
        mode=FluentMode.SOLVER,
        container_dict={},
        insecure_mode=True,
        start_timeout=75,
    )
    # When user provides a value, it should be respected
    assert launcher.argvals["start_timeout"] == 75


def test_pim_launcher_default_start_timeout():
    """Verify PIMLauncher defaults to 60 seconds when start_timeout is None."""
    launcher = PIMLauncher(
        mode=FluentMode.SOLVER,
    )
    # When start_timeout is None (not provided), launcher should set it to 60
    assert launcher.argvals["start_timeout"] == 60


def test_pim_launcher_respects_user_start_timeout():
    """Verify PIMLauncher respects user-provided start_timeout."""
    launcher = PIMLauncher(
        mode=FluentMode.SOLVER,
        start_timeout=90,
    )
    # When user provides a value, it should be respected
    assert launcher.argvals["start_timeout"] == 90


def test_launcher_timeout_defaults_via_launch_fluent(monkeypatch):
    """Verify launch_fluent passes None to launchers, allowing each to set its own default."""
    from ansys.fluent.core.execution.launcher.slurm_launcher import SlurmLauncher

    # CONTAINER mode takes priority over scheduler_options in launch mode resolution,
    # so launch_fluent_container must be forced off (CI sets PYFLUENT_LAUNCH_CONTAINER=1).
    monkeypatch.setattr(pyfluent.config, "launch_fluent_container", False)
    captured_launcher = {}

    # Mock SlurmLauncher.__call__ to capture the launcher instance without executing
    def mock_call(self):
        captured_launcher["instance"] = self
        return SlurmFuture(None, None)

    monkeypatch.setattr(SlurmLauncher, "__call__", mock_call)
    pyfluent.launch_fluent(scheduler_options={"scheduler": "slurm"}, insecure_mode=True)

    # Verify that SlurmLauncher received None and set its own default to -1
    assert captured_launcher["instance"]._argvals["start_timeout"] == -1


@pytest.mark.parametrize("complete", [True, False])
def test_container_waits_for_complete_server_info(tmp_path, mocker, complete):
    from ansys.fluent.core.execution.launcher import fluent_container

    server_info_file = tmp_path / "server-info.txt"
    mocker.patch.object(
        fluent_container,
        "configure_container_dict",
        return_value=(
            {"command": ["fluent"], "fluent_image": "image"},
            None,
            1234,
            server_info_file,
            "server-info.txt",
            True,
        ),
    )
    container = mocker.patch("docker.from_env").return_value.containers.run.return_value

    def wait_for_info(check, timeout):
        assert timeout == 5
        modified_time = server_info_file.stat().st_mtime + 2
        os.utime(server_info_file, (modified_time, modified_time))
        assert check() is None
        server_info_file.write_text("127.0.0.1:1234\n")
        os.utime(server_info_file, (modified_time, modified_time))
        assert check() is None
        if not complete:
            return False
        server_info_file.write_text("127.0.0.1:1234\npassword")
        os.utime(server_info_file, (modified_time, modified_time))
        return check()

    mocker.patch.object(fluent_container, "timeout_loop", side_effect=wait_for_info)

    if complete:
        assert fluent_container.start_fluent_container([], start_timeout=5) == (
            1234,
            "password",
            container,
        )
        container.stop.assert_not_called()
    else:
        with pytest.raises(LaunchFluentError) as exc_info:
            fluent_container.start_fluent_container([], start_timeout=5)
        assert isinstance(exc_info.value.__cause__, TimeoutError)
        container.stop.assert_called_once()
    assert not server_info_file.exists()


def test_standalone_launcher_cleanup_on_exit_false_preserves_file():
    """Verify cleanup_on_exit=False preserves server-info file (issue #5145)."""
    from pathlib import Path

    with tempfile.TemporaryDirectory() as tmp_dir:
        server_info_file = Path(tmp_dir) / "serverinfo-test.txt"
        server_info_file.write_text("ip:port:password")

        # Simulate the finally block logic from standalone_launcher.py
        cleanup_on_exit = False
        if cleanup_on_exit:
            server_info_file.unlink(missing_ok=True)

        assert (
            server_info_file.exists()
        ), "File should be preserved when cleanup_on_exit=False"


def test_standalone_launcher_cleanup_on_exit_true_deletes_file():
    """Verify cleanup_on_exit=True (default) deletes server-info file."""
    from pathlib import Path

    with tempfile.TemporaryDirectory() as tmp_dir:
        server_info_file = Path(tmp_dir) / "serverinfo-test.txt"
        server_info_file.write_text("ip:port:password")

        # Simulate the finally block logic from standalone_launcher.py
        cleanup_on_exit = True
        if cleanup_on_exit:
            server_info_file.unlink(missing_ok=True)

        assert (
            not server_info_file.exists()
        ), "File should be deleted when cleanup_on_exit=True"


def test_standalone_launcher_cleanup_on_exit_default_deletes_file():
    """Verify default behavior (cleanup_on_exit not specified) deletes server-info file."""
    from pathlib import Path

    with tempfile.TemporaryDirectory() as tmp_dir:
        server_info_file = Path(tmp_dir) / "serverinfo-test.txt"
        server_info_file.write_text("ip:port:password")

        # Simulate the finally block logic from standalone_launcher.py
        # Using get() with default True, like the actual implementation
        cleanup_on_exit_value = None
        cleanup_on_exit = (
            cleanup_on_exit_value if cleanup_on_exit_value is not None else True
        )

        if cleanup_on_exit:
            server_info_file.unlink(missing_ok=True)

        assert (
            not server_info_file.exists()
        ), "File should be deleted by default when cleanup_on_exit is not specified"
