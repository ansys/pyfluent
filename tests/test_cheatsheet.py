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

import cheatsheet_validation
from cheatsheet_validation import (
    CHEATSHEETS,
    OLDER_CHEATSHEET,
    OLDER_CHEATSHEET_VERSION_SPEC,
    Block,
    checked_blocks,
    extract_blocks,
)
import pytest

cheatsheet_context = cheatsheet_validation.cheatsheet_context


@pytest.mark.parametrize("cheatsheet", [cheatsheet for _, cheatsheet, _ in CHEATSHEETS])
def test_cheatsheet_blocks_are_classified_and_valid_python(cheatsheet):
    for block in checked_blocks(cheatsheet):
        block.compile()


@pytest.mark.parametrize(
    "cheatsheet, fluent_version_spec",
    [
        pytest.param(
            cheatsheet,
            version_spec,
            marks=pytest.mark.fluent_version(version_spec),
            id=case_id,
        )
        for case_id, cheatsheet, version_spec in CHEATSHEETS
    ],
    scope="module",
)
def test_cheatsheet_examples(cheatsheet, cheatsheet_context, request):
    """Run the documented blocks in order with their shared Fluent sessions."""
    namespace, case, created_files, replacements = cheatsheet_context
    for block in cheatsheet_validation.checked_blocks(cheatsheet):
        if block.section == "Watertight geometry workflow":
            replacements["<geometry_file>"] = [
                request.getfixturevalue("mixing_elbow_geometry_filename")
            ]
        cheatsheet_validation.execute_block(
            block, namespace, case, created_files, replacements
        )


@pytest.mark.parametrize("cheatsheet", [cheatsheet for _, cheatsheet, _ in CHEATSHEETS])
def test_cheatsheet_examples_run_in_order(mocker, cheatsheet):
    blocks = [
        Block("Quick Start", 1, ""),
        Block("Watertight geometry workflow", 1, ""),
        Block("Solution", 1, ""),
    ]
    checked = mocker.patch.object(
        cheatsheet_validation, "checked_blocks", return_value=blocks
    )
    execute = mocker.patch.object(cheatsheet_validation, "execute_block")
    request = mocker.Mock()
    request.getfixturevalue.return_value = "geometry.pmdb"
    namespace, case, created_files, replacements = {}, "case", [], {}

    test_cheatsheet_examples(
        cheatsheet, (namespace, case, created_files, replacements), request
    )

    checked.assert_called_once_with(cheatsheet)
    assert [call.args[0] for call in execute.call_args_list] == blocks
    for call in execute.call_args_list:
        assert call.args[1:] == (namespace, case, created_files, replacements)
    assert replacements["<geometry_file>"] == ["geometry.pmdb"]
    request.getfixturevalue.assert_called_once_with("mixing_elbow_geometry_filename")


def test_unclosed_python_block_is_rejected():
    with pytest.raises(ValueError, match="Unclosed Python block"):
        extract_blocks("## Example\n```{python}\nprint('example')\n")


def test_python_fences_and_non_python_blocks():
    blocks = extract_blocks(
        "## Example\n````text\n```python\n````\n"
        "~~~{python .example}\nprint('example')\n~~~\n"
    )
    assert len(blocks) == 1
    assert blocks[0].line == 6
    blocks[0].compile()


def test_placeholders_are_substituted_without_changing_other_code():
    block = Block(
        "File I/O",
        1,
        'case = "<case_file>"\n'
        'first = "<output_case_file>"\n'
        'second = "<output_case_file>"\n',
    )
    replacements = {
        "<case_file>": ["C:\\case's file.cas.h5"],
        "<output_case_file>": ["first.cas.h5", "second.cas.h5"],
    }
    namespace = {}
    source = cheatsheet_validation.substitute_placeholders(block, replacements)
    exec(block.compile(source), namespace)
    assert namespace["case"] == replacements["<case_file>"][0]
    assert namespace["first"] == "first.cas.h5"
    assert namespace["second"] == "second.cas.h5"
    assert '"<case_file>"' in block.source


def test_unknown_placeholder_is_rejected():
    block = Block("Example", 1, 'value = "<new_file>"\n')
    with pytest.raises(ValueError, match="Unmapped placeholder <new_file>"):
        cheatsheet_validation.substitute_placeholders(block, {})


@pytest.mark.parametrize("cheatsheet", [cheatsheet for _, cheatsheet, _ in CHEATSHEETS])
def test_new_python_block_requires_execution_setup(cheatsheet, tmp_path):
    source = cheatsheet.read_text(encoding="utf-8")
    updated = tmp_path / "cheat_sheet.qmd"
    updated.write_text(source + "\n## New example\n```python\npass\n```\n")
    with pytest.raises(AssertionError, match="blocks changed"):
        checked_blocks(updated)


def test_errors_point_to_the_selected_cheatsheet(tmp_path):
    path = tmp_path / "older.qmd"
    block = extract_blocks(
        "## Example\n```python\nraise RuntimeError('example')\n```\n", path
    )[0]
    with pytest.raises(RuntimeError, match="example") as exc:
        exec(block.compile())
    traceback = exc.value.__traceback__
    while traceback.tb_next:
        traceback = traceback.tb_next
    assert traceback.tb_frame.f_code.co_filename == str(path)
    assert traceback.tb_lineno == 3


@pytest.mark.parametrize(
    "requested_version, error",
    [(None, pytest.skip.Exception), ("25.2", AssertionError)],
)
def test_wrong_fluent_version_is_not_used(
    mocker, monkeypatch, tmp_path, requested_version, error
):
    pyfluent = cheatsheet_validation.pyfluent
    session = mocker.Mock()
    session.get_fluent_version.return_value.value = "26.1.0"
    mocker.patch.object(pyfluent.Solver, "from_install", return_value=session)
    monkeypatch.setattr(pyfluent.config, "launch_fluent_container", False)
    mocker.patch.object(
        cheatsheet_validation.examples, "download_file", return_value="case.cas.h5"
    )
    request = mocker.Mock()
    request.config.getoption.return_value = requested_version
    tmp_path_factory = mocker.Mock()
    tmp_path_factory.mktemp.return_value = tmp_path
    context = cheatsheet_context.__wrapped__(
        tmp_path_factory, request, OLDER_CHEATSHEET, OLDER_CHEATSHEET_VERSION_SPEC
    )
    try:
        next(context)
        with pytest.raises(error):
            pyfluent.Solver.from_install()
    finally:
        context.close()
    session.exit.assert_called_once_with()


@pytest.mark.parametrize(
    "grpc_args, fluent_version, allow_remote_host",
    [
        ({"insecure_mode": True}, "24.2.5", False),
        ({"certificates_folder": "certs"}, "25.2.3", True),
    ],
)
def test_container_connection_security_options(
    mocker, monkeypatch, tmp_path, grpc_args, fluent_version, allow_remote_host
):
    pyfluent = cheatsheet_validation.pyfluent
    solver = mocker.Mock()
    solver.get_fluent_version.return_value.value = fluent_version
    solver.connection_properties.ip = "127.0.0.1"
    solver.connection_properties.port = 50000
    solver.connection_properties.password = "password"
    meshing = mocker.Mock()
    meshing.get_fluent_version.return_value.value = fluent_version
    connected_session = mocker.Mock()
    connect = mocker.patch.object(
        pyfluent.Solver, "from_connection", return_value=connected_session
    )
    mocker.patch.object(pyfluent.Solver, "from_container", return_value=solver)
    mocker.patch.object(pyfluent.Meshing, "from_container", return_value=meshing)
    monkeypatch.setattr(pyfluent.config, "launch_fluent_container", True)
    mocker.patch.object(
        cheatsheet_validation,
        "get_grpc_launcher_args_for_gh_runs",
        return_value=grpc_args,
    )
    mocker.patch.object(
        cheatsheet_validation.examples, "download_file", return_value="case.cas.h5"
    )
    request = mocker.Mock()
    request.config.getoption.return_value = fluent_version
    tmp_path_factory = mocker.Mock()
    tmp_path_factory.mktemp.return_value = tmp_path
    context = cheatsheet_context.__wrapped__(
        tmp_path_factory, request, OLDER_CHEATSHEET, OLDER_CHEATSHEET_VERSION_SPEC
    )
    try:
        namespace, _, _, _ = next(context)
        namespace["solver"] = pyfluent.Solver.from_install()
        pyfluent.Meshing.from_install()
        connected = pyfluent.Solver.from_connection(
            ip="127.0.0.1", port=50000, password="password"
        )
    finally:
        context.close()
    for launch, session in (
        (pyfluent.Solver.from_container, solver),
        (pyfluent.Meshing.from_container, meshing),
    ):
        if fluent_version == "24.2.5":
            launch.assert_called_once_with(py=False, **grpc_args)
            session.scheme.eval.assert_called_once_with("(api-setup-python-console)")
        else:
            launch.assert_called_once_with(py=True, **grpc_args)
            session.scheme.eval.assert_not_called()
    if allow_remote_host:
        expected_kwargs = dict(grpc_args)
        expected_kwargs["allow_remote_host"] = True
        connect.assert_called_once_with(
            ip="127.0.0.1",
            port=50000,
            password="password",
            **expected_kwargs,
        )
        assert connected is connected_session
        connected_session.exit.assert_called_once_with()
    else:
        connect.assert_not_called()
        assert connected is solver
    solver.exit.assert_called_once_with()
    meshing.exit.assert_called_once_with()
