from __future__ import annotations

import math
from typing import Sequence


Vector3 = tuple[float, float, float]
_EPSILON = 1e-9


class Workplane:
    """A plane frame whose measured X/Y axes have a base-Z-positive normal."""

    __slots__ = (
        "_origin",
        "_x_point",
        "_y_point",
        "_x_axis",
        "_y_axis",
        "_z_axis",
    )

    def __init__(
        self,
        origin: Sequence[float],
        x_point: Sequence[float],
        y_point: Sequence[float],
    ) -> None:
        self._origin = self._point(origin, "origin")
        self._x_point = self._point(x_point, "x_point")
        self._y_point = self._point(y_point, "y_point")

        x_direction = self._subtract(self._x_point, self._origin)
        self._x_axis = self._normalize(x_direction, "origin and x_point")

        y_direction = self._subtract(self._y_point, self._origin)
        y_projection = self._dot(y_direction, self._x_axis)
        y_orthogonal = tuple(
            y_direction[index] - y_projection * self._x_axis[index]
            for index in range(3)
        )
        self._y_axis = self._normalize(y_orthogonal, "origin, x_point, and y_point")
        normal = self._cross(self._x_axis, self._y_axis)
        self._z_axis = (
            normal if normal[2] >= 0 else tuple(-component for component in normal)
        )

    @property
    def origin(self) -> Vector3:
        return self._origin

    @property
    def x_point(self) -> Vector3:
        return self._x_point

    @property
    def y_point(self) -> Vector3:
        return self._y_point

    @property
    def x_axis(self) -> Vector3:
        return self._x_axis

    @property
    def y_axis(self) -> Vector3:
        return self._y_axis

    @property
    def z_axis(self) -> Vector3:
        return self._z_axis

    @property
    def angle_handedness(self) -> float:
        """Sign converting positive workplane angles to base-frame rotations."""
        cross = self._cross(self._x_axis, self._y_axis)
        return 1.0 if self._dot(cross, self._z_axis) >= 0 else -1.0

    def to_base(self, x: float, y: float, z: float = 0.0) -> Vector3:
        """Convert a plane-relative position to robot-base coordinates.

        ``x`` and ``y`` are distances along the calibrated plane axes.
        ``z`` is a signed distance along the plane normal; it does not change
        the orientation of the plane.
        """
        coordinates = (float(x), float(y), float(z))
        if not all(math.isfinite(value) for value in coordinates):
            raise ValueError("Plane-relative coordinates must be finite.")

        return tuple(
            self._origin[index]
            + coordinates[0] * self._x_axis[index]
            + coordinates[1] * self._y_axis[index]
            + coordinates[2] * self._z_axis[index]
            for index in range(3)
        )

    def to_plane(self, point: Sequence[float]) -> Vector3:
        """Convert a robot-base position to workplane-relative coordinates."""
        point = self._point(point, "point")
        offset = self._subtract(point, self._origin)
        return (
            self._dot(offset, self._x_axis),
            self._dot(offset, self._y_axis),
            self._dot(offset, self._z_axis),
        )

    def with_origin_z(self, z: float) -> Workplane:
        """Shift the plane vertically so its origin uses the given base-frame Z."""
        z = float(z)
        if not math.isfinite(z):
            raise ValueError("Origin Z must be finite.")
        z_offset = z - self._origin[2]
        return Workplane(
            (self._origin[0], self._origin[1], z),
            (
                self._x_point[0],
                self._x_point[1],
                self._x_point[2] + z_offset,
            ),
            (
                self._y_point[0],
                self._y_point[1],
                self._y_point[2] + z_offset,
            ),
        )

    def to_base_xy_at_normal_height(
        self,
        x: float,
        y: float,
        normal_height: float,
    ) -> Vector3:
        """Find a base-frame point at fixed base X/Y and plane-normal height."""
        x, y, normal_height = (float(value) for value in (x, y, normal_height))
        if not all(math.isfinite(value) for value in (x, y, normal_height)):
            raise ValueError("Coordinates and normal height must be finite.")
        if abs(self._z_axis[2]) <= _EPSILON:
            raise ValueError(
                "Cannot set a vertical base-Z approach for a vertical workplane."
            )

        base_z = self._origin[2] + (
            normal_height
            - self._z_axis[0] * (x - self._origin[0])
            - self._z_axis[1] * (y - self._origin[1])
        ) / self._z_axis[2]
        return (x, y, base_z)

    @staticmethod
    def _point(point: Sequence[float], name: str) -> Vector3:
        if isinstance(point, (str, bytes)):
            raise ValueError(f"{name} must contain three finite coordinates.")
        try:
            values = tuple(float(value) for value in point)
        except (TypeError, ValueError) as error:
            raise ValueError(
                f"{name} must contain three finite coordinates."
            ) from error

        if len(values) != 3 or not all(math.isfinite(value) for value in values):
            raise ValueError(f"{name} must contain three finite coordinates.")
        return values

    @staticmethod
    def _subtract(left: Vector3, right: Vector3) -> Vector3:
        return tuple(left[index] - right[index] for index in range(3))

    @staticmethod
    def _dot(left: Vector3, right: Vector3) -> float:
        return sum(left[index] * right[index] for index in range(3))

    @staticmethod
    def _cross(left: Vector3, right: Vector3) -> Vector3:
        return (
            left[1] * right[2] - left[2] * right[1],
            left[2] * right[0] - left[0] * right[2],
            left[0] * right[1] - left[1] * right[0],
        )

    @classmethod
    def _normalize(cls, vector: Vector3, points_description: str) -> Vector3:
        length = math.sqrt(cls._dot(vector, vector))
        if length <= _EPSILON:
            raise ValueError(
                f"Calibration points do not define a plane: {points_description} "
                "must define a non-zero direction."
            )
        return tuple(component / length for component in vector)