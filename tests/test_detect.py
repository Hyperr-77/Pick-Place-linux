import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from pick_and_place_ur3.vision.geometry import centers_within


class DetectionTests(unittest.TestCase):
    def test_centers_within_tolerance_match_same_pick_location(self):
        self.assertTrue(centers_within((110, 100), (100, 100), 10))
        self.assertFalse(centers_within((111, 100), (100, 100), 10))


if __name__ == "__main__":
    unittest.main()
