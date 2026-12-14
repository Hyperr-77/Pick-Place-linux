import math
from collections.abc import Sequence

import numpy as np


class Plate:
    """Plate class for controlling the plate"""

    def __init__(self, length: float, width: float) -> None:
        self.tilt_x = 0.5
        self.tilt_y = 0.5
        self.vibrating = False

        self.length = length
        self.width = width

    def set_flat(self) -> None:
        self.tilt_x = 0.5
        self.tilt_y = 0.5

    def tilt_plate(self, tilt_x: float, tilt_y: float) -> None:
        self.tilt_x = np.clip(tilt_x, 0, 1)
        self.tilt_y = np.clip(tilt_y, 0, 1)

    def set_vibrate(self, mode: bool) -> None:
        self.vibrating = mode

    def pixel_to_position(
        self, pixel_x: int, pixel_y: int, image_width: int, image_height: int
    ) -> tuple[float, float]:
        """Map image top-left to plate origin; horizontal is length, vertical is width."""
        x = pixel_x / image_width * self.length
        y = pixel_y / image_height * self.width
        return x, y

    def pixel_box_angle(
        self,
        corners: Sequence[Sequence[float]],
        image_width: int,
        image_height: int,
    ) -> float:
        """Return a rectangle's long-axis angle in plate coordinates, in radians."""
        if image_width <= 0 or image_height <= 0:
            raise ValueError("Image dimensions must be positive.")
        if len(corners) != 4:
            raise ValueError("A rectangle must have four corners.")

        points = []
        for corner in corners:
            try:
                point = tuple(float(value) for value in corner)
            except (TypeError, ValueError) as error:
                raise ValueError(
                    "Rectangle corners must be finite x/y pairs."
                ) from error
            if len(point) != 2 or not all(math.isfinite(value) for value in point):
                raise ValueError("Rectangle corners must be finite x/y pairs.")
            points.append(point)

        longest_squared = 0.0
        long_dx = 0.0
        long_dy = 0.0
        for index, start in enumerate(points):
            end = points[(index + 1) % len(points)]
            dx = (end[0] - start[0]) * self.length / image_width
            dy = (end[1] - start[1]) * self.width / image_height
            edge_squared = dx * dx + dy * dy
            if edge_squared > longest_squared:
                longest_squared = edge_squared
                long_dx = dx
                long_dy = dy

        if longest_squared <= 0:
            raise ValueError("Rectangle corners must describe a non-zero area.")

        angle = math.atan2(long_dy, long_dx)
        return (angle + math.pi / 2) % math.pi - math.pi / 2
