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

import pytest

import ansys.fluent.core as pyfluent
from ansys.fluent.core import examples
from ansys.fluent.core.services.settings import BaseSettings
from ansys.fluent.core.solver import flobject
from ansys.fluent.core.solver.flobject import InactiveObjectError


def test_batch_mutations_defer_activity_checks(monkeypatch, mocker):
    monkeypatch.setattr(pyfluent.BatchOps, "_instance", lambda: None)
    root_cls, _ = flobject.get_cls(
        "",
        {
            "type": "group",
            "children": {
                "mesh": {
                    "type": "named-object",
                    "user_creatable": True,
                    "object_type": {"type": "group"},
                }
            },
            "commands": {
                "run": {"type": "command"},
                "rename": {"type": "command"},
            },
            "queries": {"inspect": {"type": "query"}},
        },
        version="271",
    )
    proxy = mocker.Mock(spec=BaseSettings)
    proxy.get_attrs.return_value = {"active?": False}
    proxy.get_object_names.return_value = []
    proxy.has_wildcard = mocker.Mock(return_value=False)
    proxy.is_interactive_mode.return_value = False
    root = root_cls()
    root.set_flproxy(proxy)
    other = root_cls()
    other_proxy = mocker.Mock(spec=BaseSettings)
    other_proxy.get_attrs.return_value = {"active?": False}
    other.set_flproxy(other_proxy)
    session = mocker.Mock()
    session._settings_service = proxy
    session._batch_ops_service.execute.return_value = []

    with pyfluent.BatchOps(session):
        root.mesh["mesh-1"] = {}
        root.run()
        root.rename()
        proxy.get_attrs.assert_not_called()
        assert not root.mesh.is_effectively_active()
        assert proxy.get_attrs.call_args_list[0].args[0] == ""
        with pytest.raises(InactiveObjectError):
            root.mesh.get_state()
        with pytest.raises(InactiveObjectError):
            root.inspect()
        with pytest.raises(KeyError):
            _ = root.mesh["mesh-1"]
        with pytest.raises(InactiveObjectError):
            other.mesh.set_state({})

    proxy.create.assert_called_once_with("mesh", "mesh-1")
    proxy.set_var.assert_called_once_with("mesh/mesh-1", {})
    assert proxy.execute_cmd.call_count == 2
    other_proxy.set_var.assert_not_called()
    with pytest.raises(InactiveObjectError):
        root.mesh["mesh-2"] = {}
    with pytest.raises(InactiveObjectError):
        root.run()


def test_batch_ops_create_mesh():
    solver = pyfluent.Solver.from_container(insecure_mode=True)
    mesh = solver.results.graphics.mesh
    case_file_name = examples.download_file(
        "mixing_elbow.cas.h5", "pyfluent/mixing_elbow"
    )
    with pyfluent.BatchOps(solver):
        solver.file.read(
            file_name=case_file_name, file_type="case", lightweight_setup=True
        )
        mesh["mesh-1"] = {}
        assert not solver.scheme.eval("(case-valid?)")
        assert "mesh-1" not in mesh.get_object_names()
    assert solver.scheme.eval("(case-valid?)")
    assert "mesh-1" in mesh.get_object_names()


def test_batch_ops_create_mesh_and_access_fails(new_solver_session):
    solver = new_solver_session
    mesh = solver.results.graphics.mesh
    case_file_name = examples.download_file(
        "mixing_elbow.cas.h5", "pyfluent/mixing_elbow"
    )
    with pytest.raises(KeyError):
        with pyfluent.BatchOps(solver):
            solver.file.read(
                file_name=case_file_name, file_type="case", lightweight_setup=True
            )
            mesh["mesh-1"] = {}
            mesh["mesh-1"].surfaces_list = ["wall-elbow"]
    assert not solver.scheme.eval("(case-valid?)")
