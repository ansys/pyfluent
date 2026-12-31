# Copyright (C) 2021 - 2026 Synopsys, Inc. and ANSYS, Inc. All rights reserved.
# SPDX-License-Identifier: MIT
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

"""Bounded buffer of product transcript lines, read per settings call."""

from __future__ import annotations

from collections import deque
import threading


class TranscriptBuffer:
    """Keep the most recent transcript lines and count every line received.

    Lines arrive on the transcript's worker thread. A call takes a :meth:`mark`
    before it runs and calls :meth:`since` afterwards, which returns the lines
    received in between. Old lines are dropped once ``maxlen`` is reached, so a
    call that produced more lines than the buffer keeps only the newest ones.

    Parameters
    ----------
    maxlen : int, optional
        Number of lines kept. The default is ``500``.
    """

    def __init__(self, maxlen: int = 500):
        self._lines: deque[str] = deque(maxlen=maxlen)
        #: Lines received so far, including dropped ones. Marks are taken from it.
        self._count = 0
        self._lock = threading.Lock()

    def append(self, line: str) -> None:
        """Store one line received from the transcript."""
        with self._lock:
            self._lines.append(line)
            self._count += 1

    def mark(self) -> int:
        """Return a position that :meth:`since` can measure lines from."""
        with self._lock:
            return self._count

    def since(self, mark: int) -> tuple[str, ...]:
        """Return the lines received after ``mark`` that are still buffered."""
        with self._lock:
            new = self._count - mark
            if new <= 0:
                return ()
            # A count larger than the buffer returns everything still kept.
            return tuple(list(self._lines)[-new:])
