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

"""Export resilient mode calls and events as OpenTelemetry spans.

OpenTelemetry is optional. It is imported only when a bridge is created, so
resilient mode works without it.

Example
-------
>>> from ansys.fluent.core.resilient.telemetry import OpenTelemetryBridge
>>> bridge = OpenTelemetryBridge()
>>> session.resilient.on_call(bridge.on_call)
>>> session.resilient.on_event(bridge.on_event)
"""

from __future__ import annotations

from typing import Any

from ansys.fluent.core.resilient.engine import CallRecord, ResilientEvent

_INSTRUMENTATION_NAME = "ansys.fluent.core.resilient"
_PRIMITIVE_TYPES = (str, int, float, bool)


def _otel_trace() -> Any:
    """Return the ``opentelemetry.trace`` module, or raise an informative error."""
    try:
        from opentelemetry import trace
    except ImportError as err:
        raise ImportError(
            "OpenTelemetry is needed to export resilient mode telemetry. "
            "Install it with: pip install opentelemetry-api"
        ) from err
    return trace


def _nanoseconds(seconds: float) -> int:
    return int(seconds * 1_000_000_000)


class OpenTelemetryBridge:
    """Turn resilient mode calls and events into OpenTelemetry spans.

    Each settings call becomes one span whose start time and duration match the
    call. Transcript lines of the call are added as span events. A failed call
    has an error status. Each resilient event becomes a span of zero duration.

    Parameters
    ----------
    tracer : opentelemetry.trace.Tracer, optional
        The tracer to create spans with. By default, a tracer from the global
        OpenTelemetry tracer provider is used, so the application configures
        where the spans go.

    Raises
    ------
    ImportError
        If the OpenTelemetry API is not installed. It is needed even when a
        ``tracer`` is given, for the span status values.
    """

    def __init__(self, tracer: Any = None):
        self._trace = _otel_trace()
        if tracer is None:
            tracer = self._trace.get_tracer(_INSTRUMENTATION_NAME)
        self._tracer = tracer

    def on_call(self, record: CallRecord) -> None:
        """Record ``record`` as a span. Register with ``session.resilient.on_call``."""
        start = _nanoseconds(record.started_at)
        span = self._tracer.start_span(
            f"fluent.{record.kind}",
            # The span starts when the call started, so its duration is exact.
            start_time=start,
            attributes={
                "fluent.path": record.path,
                "fluent.failed_over": record.failed_over,
            },
        )
        for line in record.transcript:
            span.add_event("fluent.transcript", {"line": line})
        if not record.ok:
            span.set_status(
                self._trace.Status(self._trace.StatusCode.ERROR, record.error or "")
            )
        span.end(end_time=start + _nanoseconds(record.duration))

    def on_event(self, event: ResilientEvent) -> None:
        """Record ``event`` as a zero-duration span. Register with ``on_event``."""
        attributes: dict[str, Any] = {
            "resilient.message": event.message,
            "resilient.kind": event.kind.value,
        }
        if event.path is not None:
            attributes["fluent.path"] = event.path
        for key, value in event.data.items():
            # Span attributes accept only primitive values.
            if isinstance(value, _PRIMITIVE_TYPES):
                attributes[f"resilient.{key}"] = value
        span = self._tracer.start_span(
            f"resilient.{event.kind.value}", attributes=attributes
        )
        span.end()


__all__ = ["OpenTelemetryBridge"]
