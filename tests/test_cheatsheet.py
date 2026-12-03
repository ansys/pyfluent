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
from cheatsheet_validation import Block, checked_blocks, extract_blocks
import pytest

cheatsheet_context = cheatsheet_validation.cheatsheet_context


def test_cheatsheet_blocks_are_classified_and_valid_python():
    for block in checked_blocks():
        block.compile()


@pytest.mark.fluent_version(">=26.1")
def test_cheatsheet_examples(cheatsheet_context, request):
    """Run the documented blocks in order with their shared Fluent sessions."""
    namespace, case, created_files, replacements = cheatsheet_context
    for block in cheatsheet_validation.checked_blocks():
        if block.section == "Watertight geometry workflow":
            replacements["<geometry_file>"] = [
                request.getfixturevalue("mixing_elbow_geometry_filename")
            ]
        cheatsheet_validation.execute_block(
            block, namespace, case, created_files, replacements
        )


def test_cheatsheet_examples_run_in_order(mocker):
    blocks = [
        Block("Quick Start", 1, ""),
        Block("Watertight geometry workflow", 1, ""),
        Block("Solution", 1, ""),
    ]
    mocker.patch.object(cheatsheet_validation, "checked_blocks", return_value=blocks)
    execute = mocker.patch.object(cheatsheet_validation, "execute_block")
    request = mocker.Mock()
    request.getfixturevalue.return_value = "geometry.pmdb"
    namespace, case, created_files, replacements = {}, "case", [], {}

    test_cheatsheet_examples((namespace, case, created_files, replacements), request)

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


def test_new_python_block_requires_execution_setup(monkeypatch, tmp_path):
    source = cheatsheet_validation.CHEATSHEET.read_text(encoding="utf-8")
    updated = tmp_path / "cheat_sheet.qmd"
    updated.write_text(source + "\n## New example\n```python\npass\n```\n")
    monkeypatch.setattr(cheatsheet_validation, "CHEATSHEET", updated)
    with pytest.raises(AssertionError, match="blocks changed"):
        checked_blocks()
