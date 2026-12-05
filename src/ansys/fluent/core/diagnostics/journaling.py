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

"""A module for controlling the writing of Fluent Python journals."""

import json
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from ansys.fluent.core.services.scheme_interpreter import SchemeInterpreter


class PythonJournalNotSupported(RuntimeError):
    """Raised when Python journal is unsupported."""

    def __init__(self):
        """Initialize PythonJournalNotSupported."""
        super().__init__(
            "Python journaling is available in Fluent version 2023 R1 or later."
        )


class Journal:
    """Run legacy journals and control Fluent Python journal recording."""

    def __init__(self, app_utilities, scheme_eval: "SchemeInterpreter | None" = None):
        """__init__ method of Journal class."""
        self._app_utilities = app_utilities
        self._scheme_eval = scheme_eval

    def start(self, file_name: str):
        """Start writing a Fluent Python journal at the specified file_name."""
        self._app_utilities.start_python_journal(journal_name=file_name)

    def stop(self):
        """Stop writing the Fluent Python journal."""
        self._app_utilities.stop_python_journal()

    def run(self, file_name: str, convert_to: str | None = None) -> None:
        """Run a journal file, optionally recording its Python equivalent.

        Parameters
        ----------
        file_name : str
            Path to the Fluent journal file to run.
        convert_to : str, optional
            If provided, record the commands from the journal as a Python
            journal at this path.

        Raises
        ------
        RuntimeError
            If no Scheme interpreter is available.
        ValueError
            If ``file_name`` is empty or ``convert_to`` is an empty string.
        """
        if self._scheme_eval is None:
            raise RuntimeError(
                "Running a journal requires a Fluent session with a Scheme interpreter."
            )
        if not file_name:
            raise ValueError("file_name must be a non-empty path.")
        if convert_to == "":
            raise ValueError("convert_to must be a non-empty path when provided.")

        if convert_to is not None:
            self.start(convert_to)
        try:
            command = f"file/read-journal {json.dumps(file_name)}"
            self._scheme_eval.eval(f"(ti-menu-load-string {json.dumps(command)})")
        finally:
            if convert_to is not None:
                self.stop()


def convert_journal(
    journal_file_names: str | list[str],
    convert_to: str | None = None,
    **launch_kwargs: Any,
) -> None:
    """Convert one or more Fluent journals to Python using a temporary session.

    Parameters
    ----------
    journal_file_names : str | list[str]
        Path or paths to the journal files to convert.
    convert_to : str, optional
        Output Python journal path. Fluent chooses the output path when omitted.
    **launch_kwargs : Any
        Additional arguments forwarded to :func:`launch_fluent`.

    Raises
    ------
    ValueError
        If ``convert_to`` is an empty string.

    Notes
    -----
    This function launches a new Fluent session and closes it after conversion.
    """
    if convert_to == "":
        raise ValueError("convert_to must be a non-empty path when provided.")

    from ansys.fluent.core import launch_fluent

    session = launch_fluent(
        journal_file_names=journal_file_names,
        topy=True if convert_to is None else convert_to,
        **launch_kwargs,
    )
    session.exit()
