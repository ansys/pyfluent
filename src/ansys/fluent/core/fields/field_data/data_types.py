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

"""Public response models returned by Fluent field-data requests."""

from collections.abc import Mapping, Sequence

import numpy as np
import numpy.typing as npt

from ansys.fluent.core.fields.field_data.requests import SurfaceDataType

__all__ = ("PathlinesData", "SurfaceData")


class SurfaceData:
    """
    Class that enables object-style access to surface data structures.

    Attributes
    ----------
    vertices : numpy.ndarray or None
        Vertex coordinates, in the precision provided by the data source.
    connectivity : numpy.ndarray or sequence of numpy.ndarray or None
        Flat connectivity or one index array per face. Fluent returns a list
        for the structured form.
    face_centroids : numpy.ndarray or None
        Face centroid coordinates.
    face_normals : numpy.ndarray or None
        Face normal vectors.
    """

    def __init__(
        self,
        surf_data: Mapping[
            SurfaceDataType, npt.NDArray[np.generic] | Sequence[npt.NDArray[np.generic]]
        ],
    ) -> None:
        """__init__ method of SurfaceData class."""
        self._surf_data = surf_data
        vertices = surf_data.get(SurfaceDataType.Vertices)
        face_centroids = surf_data.get(SurfaceDataType.FacesCentroid)
        face_normals = surf_data.get(SurfaceDataType.FacesNormal)
        if (
            not isinstance(vertices, (np.ndarray, type(None)))
            or not isinstance(face_centroids, (np.ndarray, type(None)))
            or not isinstance(face_normals, (np.ndarray, type(None)))
        ):
            raise TypeError("Only face connectivity may be a sequence of arrays.")

        self.vertices: npt.NDArray[np.generic] | None = vertices
        self.connectivity: (
            npt.NDArray[np.generic] | Sequence[npt.NDArray[np.generic]] | None
        ) = surf_data.get(SurfaceDataType.FacesConnectivity)
        self.face_centroids: npt.NDArray[np.generic] | None = face_centroids
        self.face_normals: npt.NDArray[np.generic] | None = face_normals


class PathlinesData:
    """
    Class that enables object-style access to pathlines data structure.

    Attributes
    ----------
    scalar_field_name : str
        Name of the scalar field tracked along the pathlines.
    vertices : numpy.ndarray or None
        Pathline vertex coordinates.
    lines : numpy.ndarray or sequence of numpy.ndarray or None
        Flat connectivity or one index array per line segment. Fluent returns
        a list for the structured form.
    scalar_field : numpy.ndarray or None
        Tracked scalar values.
    pathlines_count : numpy.ndarray or None
        Number of pathlines.
    particle_time : numpy.ndarray or None
        Particle time, if requested.
    """

    def __init__(
        self,
        pathlines_data_for_surface: Mapping[
            str, npt.NDArray[np.generic] | Sequence[npt.NDArray[np.generic]]
        ],
    ) -> None:
        """__init__ method of PathlinesData class."""
        self._pathlines_data_for_surface = pathlines_data_for_surface
        self.scalar_field_name: str = list(
            set(self._pathlines_data_for_surface.keys())
            - {"lines", "vertices", "pathlines-count", "particle-time"}
        )[0]
        vertices = pathlines_data_for_surface.get("vertices")
        scalar_field = pathlines_data_for_surface.get(self.scalar_field_name)
        pathlines_count = pathlines_data_for_surface.get("pathlines-count")
        particle_time = pathlines_data_for_surface.get("particle-time")
        if (
            not isinstance(vertices, (np.ndarray, type(None)))
            or not isinstance(scalar_field, (np.ndarray, type(None)))
            or not isinstance(pathlines_count, (np.ndarray, type(None)))
            or not isinstance(particle_time, (np.ndarray, type(None)))
        ):
            raise TypeError("Only pathline connectivity may be a sequence of arrays.")

        self.vertices: npt.NDArray[np.generic] | None = vertices
        self.lines: (
            npt.NDArray[np.generic] | Sequence[npt.NDArray[np.generic]] | None
        ) = pathlines_data_for_surface.get("lines")
        self.scalar_field: npt.NDArray[np.generic] | None = scalar_field
        self.pathlines_count: npt.NDArray[np.generic] | None = pathlines_count
        self.particle_time: npt.NDArray[np.generic] | None = particle_time
