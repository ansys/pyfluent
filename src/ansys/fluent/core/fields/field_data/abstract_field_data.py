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

"""Abstract contracts for Fluent field-data transports and sources."""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Callable, Hashable, Iterator, Mapping
from typing import Any, overload

import numpy as np
import numpy.typing as npt

from ansys.fluent.core.fields.field_data.data_types import (
    PathlinesData,
    SurfaceData,
)
from ansys.fluent.core.fields.field_data.requests import (
    PathlinesFieldDataRequest,
    ScalarFieldDataRequest,
    SurfaceDataType,
    SurfaceFieldDataRequest,
    VectorFieldDataRequest,
)

__all__ = (
    "AbstractFieldData",
    "BaseFieldDataSource",
    "FieldBatch",
    "FieldDataSource",
)


class BaseFieldDataSource(ABC):
    """Abstract contract for a user-facing field-data source.

    This contract belongs to the wrapper layer, not to a transport service. It
    describes how callers resolve surfaces and retrieve data after a transport
    specific :class:`AbstractFieldData` implementation has been connected.

    :class:`~ansys.fluent.core.fields.field_data.live_field_data.LiveFieldData` is the
    standard implementation.
    """

    @abstractmethod
    def get_surface_ids(self, surfaces: list[str | int | object]) -> list[int]:
        """Retrieve a list of surface IDs based on input surface names or numerical identifiers."""
        pass

    # Each request type returns exactly one kind of value, so the overloads let
    # callers use the result without narrowing. Scalar and vector arrays are
    # float32 or float64 depending on the solver precision.
    @overload
    @abstractmethod
    def get_field_data(
        self, obj: SurfaceFieldDataRequest
    ) -> dict[int | str, SurfaceData]: ...

    @overload
    @abstractmethod
    def get_field_data(
        self, obj: PathlinesFieldDataRequest
    ) -> dict[int | str, PathlinesData]: ...

    @overload
    @abstractmethod
    def get_field_data(
        self, obj: ScalarFieldDataRequest | VectorFieldDataRequest
    ) -> dict[int | str, npt.NDArray[np.float32 | np.float64]]: ...

    @abstractmethod
    def get_field_data(
        self,
        obj: (
            SurfaceFieldDataRequest
            | ScalarFieldDataRequest
            | VectorFieldDataRequest
            | PathlinesFieldDataRequest
        ),
    ) -> "Mapping[int | str, SurfaceData | PathlinesData | npt.NDArray[np.float32 | np.float64]]":
        """
        Retrieve the field data for a given request.

        This method processes the specified request and returns the corresponding
        field data in a structured format.

        Returns
        -------
            Dict[int | str, SurfaceData | PathlinesData | np.ndarray]: A dictionary where keys represent surface
            IDs or names, and values contain the corresponding field data.
        """
        pass


class FieldDataSource(BaseFieldDataSource, ABC):
    """Abstract contract for a field-data source that supports batching.

    This extends :class:`BaseFieldDataSource` with the factory method needed to
    create a :class:`FieldBatch`. The concrete source uses that batch to collect
    requests and return a batched response.

    :class:`~ansys.fluent.core.fields.field_data.live_field_data.LiveFieldData` fulfills
    this contract and returns a
    :class:`~ansys.fluent.core.fields.field_data.live_field_data.Batch` from
    :meth:`~ansys.fluent.core.fields.field_data.live_field_data.LiveFieldData.new_batch`.
    """

    @abstractmethod
    def new_batch(self) -> FieldBatch:
        """Create a new field batch."""
        pass


class FieldBatch(ABC):
    """Abstract contract for collecting and executing field-data requests.

    A batch belongs to a :class:`FieldDataSource`. It accepts request models,
    sends them through the source's transport adapter, and returns a field-data
    source containing the response.

    :class:`~ansys.fluent.core.fields.field_data.live_field_data.Batch` is the standard
    implementation and
    :class:`~ansys.fluent.core.fields.field_data.live_field_data.BatchFieldData` is its
    response container.
    """

    @abstractmethod
    def get_surface_ids(self, surfaces: list[str | int | object]) -> list[int]:
        """Retrieve a list of surface IDs based on input surface names or numerical identifiers."""
        pass

    @abstractmethod
    def add_requests(
        self,
        obj: (
            SurfaceFieldDataRequest
            | ScalarFieldDataRequest
            | VectorFieldDataRequest
            | PathlinesFieldDataRequest
        ),
        *args: SurfaceFieldDataRequest
        | ScalarFieldDataRequest
        | VectorFieldDataRequest
        | PathlinesFieldDataRequest,
    ) -> FieldBatch:
        """
        Add field data requests for surfaces, scalars, vectors, or pathlines.

        This method allows users to specify multiple field data requests, which will
        later be processed when retrieving responses.
        """
        pass

    @abstractmethod
    def get_response(self) -> BaseFieldDataSource:
        """
        Retrieve the response containing data for previously added field requests.

        This method processes all pending requests and returns the corresponding
        field data.
        """
        pass


class AbstractFieldData(ABC):
    """Abstract base class for the field data service."""

    # Returns whether solution data is available in the Fluent session.
    is_data_valid: Callable[[], bool]

    @abstractmethod
    def get_scalar_field_range(
        self, field: str, node_value: bool = False, surface_ids: list[int] | None = None
    ) -> list[float]:
        """Get the range (minimum and maximum values) of the field.

        Parameters
        ----------
        field: str
            Field name
        node_value: bool
        surface_ids : List[int], optional
            List of surface IDS for the surface data.

        Returns
        -------
        List[float]
        """
        pass

    @abstractmethod
    def get_scalar_fields_info(self) -> dict[str, dict[str, str]]:
        """Get fields information (field name, domain, and section).

        Returns
        -------
        Dict
        """
        pass

    @abstractmethod
    def get_vector_fields_info(self) -> dict[str, dict[str, str]]:
        """Get vector fields information (vector components).

        Returns
        -------
        Dict
        """
        pass

    @abstractmethod
    def get_surfaces_info(self) -> dict[str, dict[str, str | int | list[int]]]:
        """Get surfaces information (surface name, ID, and type).

        Returns
        -------
        Dict
        """
        pass

    @abstractmethod
    def get_solver_mesh_nodes_float(
        self, domain_id: int, thread_id: int
    ) -> list[float]:
        """Get mesh node -> floating point precision.

        Returns
        -------
        List[float]
        """
        pass

    @abstractmethod
    def get_solver_mesh_nodes_double(
        self, domain_id: int, thread_id: int
    ) -> list[float]:
        """Get mesh node -> double precision.

        Returns
        -------
        List[float]
        """
        pass

    @abstractmethod
    def get_solver_mesh_elements(self, domain_id: int, thread_id: int) -> list[float]:
        """Get mesh elements.

        Returns
        -------
        List[float]
        """
        pass

    @abstractmethod
    def _get_surface_data(
        self,
        data_types: list["SurfaceDataType"],
        surfaces: list[int | str],
        overset_mesh: bool | None = False,
    ) -> Iterator[Any]:
        """Get surface data (vertices, faces connectivity, centroids, and normals).

        Returns the gRPC chunk stream; pass it to ``extract_fields``.
        """
        pass

    @abstractmethod
    def _add_surfaces_request(
        self,
        data_types: list["SurfaceDataType"],
        surfaces: list[int | str],
        overset_mesh: bool | None = False,
    ) -> None:
        """Add a surface data request to the batched fields request."""
        pass

    @abstractmethod
    def _get_scalar_field_data(
        self,
        field_name: str,
        surfaces: list[int | str],
        node_value: bool | None = True,
        boundary_value: bool | None = True,
    ) -> Iterator[Any]:
        """Get scalar field data on a surface.

        Returns the gRPC chunk stream; pass it to ``extract_fields``.
        """
        pass

    @abstractmethod
    def _add_scalar_fields_request(
        self,
        field_name: str,
        surfaces: list[int | str],
        node_value: bool | None = True,
        boundary_value: bool | None = True,
    ) -> None:
        """Add a scalar field request to the batched fields request."""
        pass

    @abstractmethod
    def _get_vector_field_data(
        self,
        field_name: str,
        surfaces: list[int | str],
    ) -> Iterator[Any]:
        """Get vector field data on a surface.

        Returns the gRPC chunk stream; pass it to ``extract_fields``.
        """
        pass

    @abstractmethod
    def _add_vector_fields_request(self, field_name: str, surfaces: list[int | str]):
        """Add a vector field request to the batched fields request."""
        pass

    @abstractmethod
    def _get_pathlines_field_data(
        self,
        field_name: str,
        surfaces: list[int | str],
        additional_field_name: str = "",
        provide_particle_time_field: bool | None = False,
        node_value: bool | None = True,
        steps: int | None = 500,
        step_size: float | int | None = 500,
        skip: int | None = 0,
        reverse: bool | None = False,
        accuracy_control_on: bool | None = False,
        tolerance: float | None = 0.001,
        coarsen: int | None = 1,
        velocity_domain: str | None = "all-phases",
        zones: list[str] | None = None,
    ) -> Iterator[Any]:
        """Get the pathlines field data on a surface.

        Returns the gRPC chunk stream; pass it to ``extract_fields``.
        """
        pass

    @abstractmethod
    def _add_pathlines_fields_request(
        self,
        field_name: str,
        surfaces: list[int | str],
        additional_field_name: str = "",
        provide_particle_time_field: bool | None = False,
        node_value: bool | None = True,
        steps: int | None = 500,
        step_size: float | int | None = 500,
        skip: int | None = 0,
        reverse: bool | None = False,
        accuracy_control_on: bool | None = False,
        tolerance: float | None = 0.001,
        coarsen: int | None = 1,
        velocity_domain: str | None = "all-phases",
        zones: list[str] | None = None,
    ) -> None:
        """Add a pathlines field request to the batched fields request."""
        pass

    @abstractmethod
    def extract_fields(
        self, chunk_iterator: Iterator[object]
    ) -> dict[Hashable, dict[int, dict[str, npt.NDArray[np.generic]]]]:
        """Extract fields from the chunk iterator.

        The result is keyed by the request descriptor (a tuple of key/value
        pairs) and then by surface ID.
        """
        pass

    @abstractmethod
    def get_batched_fields(self) -> Iterator[object]:
        """Get the batched fields from the service.

        Returns the gRPC chunk stream; pass it to ``extract_fields``.
        """
        pass
