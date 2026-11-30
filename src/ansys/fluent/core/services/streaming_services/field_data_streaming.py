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

"""Module for Field data streaming."""

from collections.abc import Callable
from typing import TYPE_CHECKING

from ansys.fluent.core.services._service_protocols import ChunkParserProtocol
from ansys.fluent.core.services.streaming_services.streaming import StreamingService

if TYPE_CHECKING:
    from ansys.fluent.core._grpc_services.field_data_service import (  # noqa: F401
        FieldDataService as FieldDataServiceV1,
    )
    from ansys.fluent.core._grpc_services.field_data_service_v0 import (  # noqa: F401
        FieldDataService as FieldDataServiceV0,
    )


class FieldDataStreaming(StreamingService["FieldDataServiceV0 | FieldDataServiceV1"]):
    """Class wrapping the Field gRPC streaming service of Fluent.

    Parameters
    ----------
    session_id : str
        Session ID.
    service : FieldDataService
        FieldData streaming service.
    """

    def __init__(
        self,
        service: "FieldDataServiceV0 | FieldDataServiceV1",
        chunk_parser: Callable[["FieldDataStreaming"], ChunkParserProtocol],
    ) -> None:
        """Initialize FieldDataStreaming."""
        super().__init__(
            stream_begin_method="BeginFieldsStreaming",
            target=type(self)._process_streaming,
            streaming_service=service,
        )
        self._chunk_parser = chunk_parser

    def _process_streaming(self, id, stream_begin_method, started_evt, *args, **kwargs):
        """Processes field data streaming."""
        self._chunk_parser(self).extract_fields(
            self._streaming_service._process_streaming(
                *args,
                id=id,
                stream_begin_method=stream_begin_method,
                started_evt=started_evt,
                **kwargs,
            )
        )

    def callbacks(self) -> list[list[object]]:
        """Get list of callbacks along with arguments and keyword arguments."""
        return list(self._service_callbacks.values())
