import math
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from pick_and_place_ur3.plate import Plate


class PlateTests(unittest.TestCase):
    def test_pixel_position_maps_image_origin_to_plate_origin(self):
        plate = Plate(length=0.435, width=0.243)

        x, y = plate.pixel_to_position(0, 0, 1920, 1080)

        self.assertAlmostEqual(x, 0.0)
        self.assertAlmostEqual(y, 0.0)

        x, y = plate.pixel_to_position(1920, 1080, 1920, 1080)

        self.assertAlmostEqual(x, 0.435)
        self.assertAlmostEqual(y, 0.243)

        x, y = plate.pixel_to_position(1280, 534, 1920, 1080)
        self.assertAlmostEqual(x, 0.29, places=2)
        self.assertAlmostEqual(y, 0.12, places=2)

    def test_pixel_box_angle_returns_long_axis_angle_in_plate_coordinates(self):
        plate = Plate(length=0.435, width=0.243)
        theta = math.radians(30)
        long_edge = (
            0.1 * math.cos(theta) * 1920 / plate.length,
            0.1 * math.sin(theta) * 1080 / plate.width,
        )
        short_edge = (
            -0.03 * math.sin(theta) * 1920 / plate.length,
            0.03 * math.cos(theta) * 1080 / plate.width,
        )
        origin = (500.0, 300.0)
        corners = (
            origin,
            (origin[0] + long_edge[0], origin[1] + long_edge[1]),
            (
                origin[0] + long_edge[0] + short_edge[0],
                origin[1] + long_edge[1] + short_edge[1],
            ),
            (origin[0] + short_edge[0], origin[1] + short_edge[1]),
        )

        angle = plate.pixel_box_angle(corners, 1920, 1080)
        reversed_angle = plate.pixel_box_angle(
            tuple(reversed(corners)),
            1920,
            1080,
        )

        self.assertAlmostEqual(angle, theta)
        self.assertAlmostEqual(reversed_angle, theta)


if __name__ == "__main__":
    unittest.main()
