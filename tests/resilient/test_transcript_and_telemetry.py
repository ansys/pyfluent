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

"""Per-call records, transcript windows and the OpenTelemetry bridge."""

import logging
import sys

from _resilient_fakes import FakeAdapter, FakeSession
import pytest

from ansys.fluent.core.resilient.engine import (
    EventKind,
    ResilientConfig,
    ResilientEvent,
    enable_resilient_mode,
)
from ansys.fluent.core.resilient.engine.interceptor import ResilientSettingsService
from ansys.fluent.core.resilient.engine.transcript import TranscriptBuffer
from ansys.fluent.core.resilient.telemetry import OpenTelemetryBridge

pytestmark = pytest.mark.resilient


def _enable(adapter=None, **config):
    session = FakeSession()
    enable_resilient_mode(
        session,
        ResilientConfig(**config),
        adapter=adapter or FakeAdapter(),
        journal_complete=True,
    )
    records = []
    session.resilient.on_call(records.append)
    return session, records


def _set(session, path, value):
    # Writes go through the settings service, which is what resilient mode wraps.
    session._settings_service.set_var(path, value)


# -- transcript buffer -----------------------------------------------------------


def test_transcript_window_holds_only_lines_received_after_the_mark():
    buffer = TranscriptBuffer()
    buffer.append("before")
    mark = buffer.mark()
    buffer.append("first")
    buffer.append("second")
    assert buffer.since(mark) == ("first", "second")


def test_transcript_window_is_empty_when_nothing_arrived():
    buffer = TranscriptBuffer()
    assert buffer.since(buffer.mark()) == ()


def test_transcript_window_keeps_only_the_newest_lines_when_it_overflows():
    buffer = TranscriptBuffer(maxlen=3)
    mark = buffer.mark()
    for index in range(5):
        buffer.append(str(index))
    # Two lines were dropped from the buffer, so only the newest three remain.
    assert buffer.since(mark) == ("2", "3", "4")


def test_transcript_window_is_relative_to_each_mark():
    buffer = TranscriptBuffer()
    first = buffer.mark()
    buffer.append("a")
    second = buffer.mark()
    buffer.append("b")
    assert buffer.since(first) == ("a", "b")
    assert buffer.since(second) == ("b",)


# -- per-call records ------------------------------------------------------------


def test_top_level_calls_are_recorded_with_their_kind_and_path():
    session, records = _enable()
    # "report" is not irreversible, so no automatic checkpoint is taken.
    session.settings.commands["report"] = lambda: "done"
    _set(session, "setup.intensity", 0.2)
    session._settings_service.execute_cmd("", "report")
    assert [r.kind for r in records] == ["set", "command"]
    assert records[0].path.endswith("setup.intensity")
    assert records[1].path == "report"
    assert all(record.ok for record in records)


def test_a_rejected_write_is_recorded_as_failed_and_the_error_is_still_raised():
    # Bounds checking is off so the server's own error is what gets recorded.
    session, records = _enable(check_bounds=False)

    def reject(value):
        if value > 1.0:
            raise RuntimeError("Value is not in range.")

    session.settings.setup.intensity.reject = reject
    with pytest.raises(RuntimeError, match="not in range"):
        _set(session, "setup.intensity", 1.5)
    (record,) = records
    assert not record.ok
    assert "not in range" in record.error


def test_a_listener_error_does_not_break_the_call_or_other_listeners():
    session, records = _enable()

    def broken(record):
        raise ValueError("listener bug")

    session.resilient.on_call(broken)
    _set(session, "setup.intensity", 0.3)
    assert session.settings.setup.intensity.value == 0.3
    assert records[-1].ok


def test_transcript_lines_written_during_a_call_are_attached_to_that_call():
    sinks = []
    adapter = FakeAdapter()
    adapter.stream_transcript = lambda session, sink: sinks.append(sink) or None
    session, records = _enable(adapter=adapter, transcript=True)

    def write_transcript(value):
        # Fluent prints while the call runs, on the transcript worker thread.
        sinks[0](f"set to {value}")

    session.settings.setup.intensity.reject = write_transcript
    _set(session, "setup.intensity", 0.7)
    assert records[-1].transcript == ("set to 0.7",)


def test_transcript_stream_can_be_turned_off():
    streams = []
    adapter = FakeAdapter()
    adapter.stream_transcript = lambda session, sink: streams.append(sink) or None
    _enable(adapter=adapter, transcript=False)
    assert streams == []


def test_disabling_resilient_mode_stops_the_transcript_stream():
    stopped = []
    adapter = FakeAdapter()
    adapter.stream_transcript = lambda session, sink: lambda: stopped.append(True)
    session, _ = _enable(adapter=adapter, transcript=True)
    session.resilient.disable()
    assert stopped == [True]


def test_transcript_stop_that_raises_does_not_break_disable():
    adapter = FakeAdapter()

    def stop():
        raise RuntimeError("already closed")

    adapter.stream_transcript = lambda session, sink: stop
    session, _ = _enable(adapter=adapter, transcript=True)
    session.resilient.disable()
    assert not isinstance(session._settings_service, ResilientSettingsService)


def test_transcript_stream_that_fails_to_start_is_logged_and_calls_still_work(
    caplog,
):
    adapter = FakeAdapter()

    def fail(session, sink):
        raise RuntimeError("no transcript")

    adapter.stream_transcript = fail
    with caplog.at_level(logging.WARNING):
        session, records = _enable(adapter=adapter, transcript=True)
    assert "Could not stream the transcript" in caplog.text
    _set(session, "setup.intensity", 0.8)
    assert records[-1].transcript == ()


# -- OpenTelemetry bridge --------------------------------------------------------


class _FakeSpan:
    def __init__(self, name, start_time=None, attributes=None):
        self.name = name
        self.start_time = start_time
        self.attributes = dict(attributes or {})
        self.events = []
        self.status = None
        self.end_time = None

    def add_event(self, name, attributes):
        self.events.append((name, attributes))

    def set_status(self, status):
        self.status = status

    def end(self, end_time=None):
        self.end_time = end_time


class _FakeTracer:
    def __init__(self):
        self.spans = []

    def start_span(self, name, start_time=None, attributes=None):
        span = _FakeSpan(name, start_time, attributes)
        self.spans.append(span)
        return span


class _FakeTraceModule:
    class StatusCode:
        ERROR = "ERROR"

    class Status:
        def __init__(self, code, description=""):
            self.code = code
            self.description = description


@pytest.fixture
def fake_otel(monkeypatch):
    from ansys.fluent.core.resilient import telemetry

    monkeypatch.setattr(telemetry, "_otel_trace", lambda: _FakeTraceModule)
    return _FakeTracer()


def _call_record(**overrides):
    from ansys.fluent.core.resilient.engine import CallRecord

    values = dict(
        kind="set",
        path="settings.setup.value",
        ok=True,
        started_at=1000.0,
        duration=0.25,
        error=None,
        failed_over=False,
        transcript=(),
    )
    values.update(overrides)
    return CallRecord(**values)


def test_call_becomes_a_span_that_starts_and_ends_when_the_call_did(fake_otel):
    OpenTelemetryBridge(tracer=fake_otel).on_call(_call_record())
    (span,) = fake_otel.spans
    assert span.name == "fluent.set"
    assert span.start_time == 1_000_000_000_000
    assert span.end_time == 1_000_250_000_000
    assert span.attributes["fluent.path"] == "settings.setup.value"
    assert span.attributes["fluent.failed_over"] is False
    assert span.status is None


def test_failed_call_has_an_error_status(fake_otel):
    OpenTelemetryBridge(tracer=fake_otel).on_call(
        _call_record(ok=False, error="bad value")
    )
    (span,) = fake_otel.spans
    assert span.status.code == "ERROR"
    assert span.status.description == "bad value"


def test_transcript_lines_become_span_events(fake_otel):
    OpenTelemetryBridge(tracer=fake_otel).on_call(
        _call_record(kind="command", transcript=("one", "two"))
    )
    (span,) = fake_otel.spans
    assert [event[1]["line"] for event in span.events] == ["one", "two"]


def test_event_becomes_a_span_with_primitive_data_only(fake_otel):
    event = ResilientEvent(
        kind=EventKind.FAILOVER,
        message="moved to standby",
        path="settings.setup.value",
        data={"count": 2, "ok": True, "payload": {"nested": 1}},
    )
    OpenTelemetryBridge(tracer=fake_otel).on_event(event)
    (span,) = fake_otel.spans
    assert span.name == f"resilient.{EventKind.FAILOVER.value}"
    assert span.attributes["resilient.message"] == "moved to standby"
    assert span.attributes["resilient.count"] == 2
    assert span.attributes["resilient.ok"] is True
    # Span attributes cannot hold nested containers, so they are skipped.
    assert "resilient.payload" not in span.attributes


def test_missing_opentelemetry_gives_an_install_hint(monkeypatch):
    # A None entry makes the import fail, as if the package were not installed.
    monkeypatch.setitem(sys.modules, "opentelemetry", None)
    with pytest.raises(ImportError, match="pip install opentelemetry-api"):
        OpenTelemetryBridge()


def test_bridge_works_with_the_installed_opentelemetry_api():
    pytest.importorskip("opentelemetry.trace")
    from ansys.fluent.core.resilient.engine import CallRecord

    bridge = OpenTelemetryBridge()
    bridge.on_call(
        CallRecord(
            kind="set",
            path="settings.setup.value",
            ok=False,
            started_at=1000.0,
            duration=0.1,
            error="boom",
        )
    )
    bridge.on_event(ResilientEvent(kind=EventKind.FAILOVER, message="moved"))
