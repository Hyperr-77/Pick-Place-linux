import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from pick_and_place_ur3.plate import Plate


class PlateTests(unittest.TestCase):
    def test_pixel_position_maps_rotated_image_to_short_x_and_long_y(self):
        plate = Plate(length=0.435, width=0.243)

        x, y = plate.pixel_to_position(0, 0, 1920, 1080)

        self.assertAlmostEqual(x, 0.243)
        self.assertAlmostEqual(y, 0.435)

        x, y = plate.pixel_to_position(1920, 1080, 1920, 1080)

        self.assertAlmostEqual(x, 0.0)
        self.assertAlmostEqual(y, 0.0)


if __name__ == "__main__":
    unittest.main()
