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

"""Structural types of the backends wrapped by the high-level services.

The gRPC and REST backends declare these methods with differing (and in some
places inaccurate) annotations, so the high-level services depend on these
protocols instead of on a concrete backend class.
"""

from collections.abc import Callable, Generator, Iterator
import os
import threading
from typing import TYPE_CHECKING, Protocol

from google.protobuf.message import Message

from ansys.api.fluent.v0.variant_pb2 import Variant
from ansys.fluent.core._tools.settings.state_types import StateType
from ansys.fluent.core.services.abstract_object_model import ValueT

if TYPE_CHECKING:
    from ansys.fluent.core.services.streaming_services._events_info_store import (
        EventInfoBase,
        SolverEvent,
    )


class StreamingBackendProtocol(Protocol):
    """Backend that starts and stops a gRPC stream."""

    def begin_streaming(
        self,
        request: Message,
        started_evt: threading.Event,
        id: str,
        stream_begin_method: str,
    ) -> Generator[Message, None, None] | None: ...

    def end_streaming(self, id: str, stream_begin_method: str) -> None: ...


class ChunkParserProtocol(Protocol):
    """Parser that extracts field data from a stream of chunks."""

    def extract_fields(self, chunk_iterator: Iterator[Message]) -> object: ...


class SettingsServiceProtocol(Protocol):
    """Settings backend used by :class:`~ansys.fluent.core.services.settings.BaseSettings`."""

    def set_var(self, path: str, value: StateType) -> None: ...

    def get_var(self, path: str) -> StateType: ...

    def rename(self, path: str, new: str, old: str) -> None: ...

    def create(self, path: str, name: str) -> None: ...

    def delete(self, path: str, name: str) -> None: ...

    def get_object_names(self, path: str) -> list[str]: ...

    def get_list_size(self, path: str) -> int: ...

    def resize_list_object(self, path: str, size: int) -> None: ...

    # The REST backend adds backend-specific keyword parameters (``full``,
    # ``force``) to these three, so only the return types are fixed here.
    get_static_info: Callable[..., dict[str, ValueT]]

    execute_cmd: Callable[..., StateType]

    execute_query: Callable[..., StateType]

    def get_attrs(
        self, path: str, attrs: list[str], recursive: bool = False
    ) -> dict[str, StateType]: ...


class SettingsServiceV1Protocol(SettingsServiceProtocol, Protocol):
    """Settings backend that also resolves wildcards (v1 proto API)."""

    def is_wildcard(self, input: str | None = None) -> bool: ...


class EventSubscriptionProtocol(Protocol):
    """Handle returned when subscribing to a datamodel event."""

    def unsubscribe(self) -> None: ...


class SubscriptionListProtocol(Protocol):
    """Registry of the datamodel event subscriptions of a service."""

    def unsubscribe_while_deleting(
        self, rules: str, path: str, deletion_stage: str
    ) -> None: ...


class ObjectModelServiceProtocol(Protocol):
    """Datamodel backend used by :class:`~ansys.fluent.core.services.object_model.ObjectModelBase`.

    Operations that modify the datamodel return the new state and the deleted paths,
    which the caller uses to update its cache.
    """

    @property
    def subscriptions(self) -> SubscriptionListProtocol: ...

    def get_attribute_value(self, rules: str, path: str, attribute: str) -> ValueT: ...

    def get_state(self, rules: str, path: str) -> ValueT: ...

    def get_object_names(self, rules: str, path: str) -> list[str]: ...

    def rename(
        self, rules: str, path: str, new_name: str
    ) -> tuple[Variant, list[str]]: ...

    def delete_child_objects(
        self, rules: str, path: str, obj_type: str, child_names: list[str]
    ) -> tuple[Variant, list[str]]: ...

    def delete_all_child_objects(
        self, rules: str, path: str, obj_type: str
    ) -> tuple[Variant, list[str]]: ...

    def set_state(
        self, rules: str, path: str, state: ValueT
    ) -> tuple[Variant, list[str]]: ...

    def fix_state(
        self, rules: str, path: str | list[tuple[str, str]]
    ) -> tuple[Variant, list[str]]: ...

    def update_dict(
        self,
        rules: str,
        path: str,
        dict_state: dict[str, ValueT],
        recursive: bool = False,
    ) -> tuple[Variant, list[str]]: ...

    def delete_object(self, rules: str, path: str) -> tuple[Variant, list[str]]: ...

    def execute_command(
        self, rules: str, path: str, command: str, args: dict[str, ValueT]
    ) -> tuple[ValueT, Variant, list[str]]: ...

    def execute_query(
        self, rules: str, path: str, query: str, args: dict[str, ValueT]
    ) -> ValueT: ...

    def create_command_arguments(self, rules: str, path: str, command: str) -> str: ...

    def delete_command_arguments(
        self, rules: str, path: str, command: str, commandid: str
    ) -> None: ...

    def register_command_arguments(
        self, rules: str, path: str, command: str, commandid: str
    ) -> None: ...

    def release_command_arguments(
        self, rules: str, path: str, command: str, commandid: str
    ) -> None: ...

    def delete_all_command_arguments(self) -> None: ...

    def get_static_info(self, rules: str) -> dict[str, ValueT]: ...

    def subscribe_events(
        self, request_dict: dict[str, ValueT]
    ) -> list[dict[str, ValueT]]: ...

    def unsubscribe_events(self, tags: list[str]) -> list[dict[str, ValueT]]: ...

    def unsubscribe_all_events(self) -> None: ...

    def add_on_child_created(
        self, rules: str, path: str, child_type: str, cb: Callable[[str], None]
    ) -> EventSubscriptionProtocol: ...

    def add_on_deleted(
        self, rules: str, path: str, cb: Callable[[], None]
    ) -> EventSubscriptionProtocol: ...

    def add_on_changed(
        self, rules: str, path: str, cb: Callable[[ValueT], None]
    ) -> EventSubscriptionProtocol: ...

    def add_on_affected(
        self, rules: str, path: str, cb: Callable[[], None]
    ) -> EventSubscriptionProtocol: ...

    def add_on_affected_at_type_path(
        self, rules: str, path: str, child_type: str, cb: Callable[[], None]
    ) -> EventSubscriptionProtocol: ...

    def add_on_command_executed_old(
        self,
        rules: str,
        path: str,
        command: str,
        obj: object,
        cb: Callable[[str, ValueT], None],
    ) -> EventSubscriptionProtocol: ...

    def add_on_command_executed(
        self, rules: str, path: str, cb: Callable[[str, ValueT], None]
    ) -> EventSubscriptionProtocol: ...

    def add_on_attribute_changed(
        self, rules: str, path: str, attribute: str, cb: Callable[[ValueT], None]
    ) -> EventSubscriptionProtocol: ...

    def add_on_command_attribute_changed(
        self,
        rules: str,
        path: str,
        command: str,
        attribute: str,
        cb: Callable[[ValueT], None],
    ) -> EventSubscriptionProtocol: ...


class ObjectModelServiceV1Protocol(ObjectModelServiceProtocol, Protocol):
    """Datamodel backend that can also create objects (v1 proto API)."""

    def create_object(
        self, rules: str, path: str, name: str
    ) -> tuple[Variant, list[str]]: ...


class ErrorStateProtocol(Protocol):
    """Shared Fluent server error state."""

    @property
    def name(self) -> str: ...

    @property
    def details(self) -> str: ...

    def set(self, name: str, details: str) -> None: ...


class SessionIdProtocol(Protocol):
    """Session that can be identified by its ID."""

    @property
    def id(self) -> str: ...


class EventsServiceProtocol(StreamingBackendProtocol, Protocol):
    """Events backend used by the high-level events services and their manager."""

    def register_pause_on_solution_events(
        self, solution_event: "SolverEvent"
    ) -> int: ...

    def resume_on_solution_event(self, registration_id: int) -> None: ...

    def unregister_pause_on_solution_events(self, registration_id: int) -> None: ...

    def event_from_proto_field(self, field_name: str) -> str: ...

    def _construct_event_info(
        self,
        response: Message,
        event: object,
        event_info_cls: "type[EventInfoBase] | None",
    ) -> "EventInfoBase": ...

    def _process_streaming(
        self,
        id: str,
        stream_begin_method: str,
        started_evt: threading.Event,
        *args: object,
        **kwargs: object,
    ) -> Iterator[Message]: ...


class _ApplicationRuntimeCommonProtocol(Protocol):
    def get_product_version(self) -> str: ...

    def get_build_info(self) -> tuple[str, str, str, str]: ...

    def get_controller_process_info(self) -> tuple[int, str, str]: ...

    def get_solver_process_info(self) -> tuple[int, str, str]: ...

    def start_python_journal(self, journal_name: str | None = None) -> str: ...

    def stop_python_journal(self, journal_id: str | None = None) -> str: ...

    def is_beta_enabled(self) -> bool: ...

    def enable_beta(self) -> None: ...

    def exit(self) -> None: ...

    def set_working_directory(self, path: "os.PathLike[str] | str") -> None: ...


class ApplicationRuntimeServiceProtocol(_ApplicationRuntimeCommonProtocol, Protocol):
    """Application runtime backend (v1 proto API)."""

    def get_mode(self) -> str: ...

    def get_dimension(self) -> int: ...

    def get_precision(self) -> str: ...

    def get_processor_count(self) -> int: ...

    def get_ui_mode(self) -> str: ...

    def get_graphics_driver(self) -> str: ...

    def get_gpu_config(self) -> bool | list[int]: ...

    def set_idle_timeout(self, timeout: int) -> None: ...


class ApplicationRuntimeServiceV0Protocol(_ApplicationRuntimeCommonProtocol, Protocol):
    """Application runtime backend (v0 proto API)."""

    def get_app_mode(self) -> str: ...

    def is_wildcard(self, input: str | None = None) -> bool: ...

    def is_solution_data_available(self) -> bool: ...

    def register_pause_on_solution_events(
        self, solution_event: "SolverEvent"
    ) -> int: ...

    def resume_on_solution_event(self, registration_id: int) -> None: ...

    def unregister_pause_on_solution_events(self, registration_id: int) -> None: ...
