import math
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from pick_and_place_ur3.robot import Workplane


class WorkplaneTests(unittest.TestCase):
    def test_maps_relative_coordinates_on_a_horizontal_plane(self):
        workplane = Workplane(
            origin=(1, 2, 3),
            x_point=(2, 2, 3),
            y_point=(1, 3, 3),
        )

        self.assertEqual(workplane.to_base(0, 0), (1, 2, 3))
        self.assertEqual(workplane.to_base(0.25, 0.5), (1.25, 2.5, 3))
        self.assertEqual(workplane.to_base(0, 0, 0.1), (1, 2, 3.1))

    def test_maps_coordinates_on_a_tilted_plane(self):
        workplane = Workplane(
            origin=(0, 0, 0),
            x_point=(1, 0, 1),
            y_point=(0, 1, 0),
        )

        result = workplane.to_base(2, 3, 0.5)

        self.assertAlmostEqual(result[0], 1.5 / math.sqrt(2))
        self.assertAlmostEqual(result[1], 3)
        self.assertAlmostEqual(result[2], 2.5 / math.sqrt(2))

    def test_orients_positive_height_toward_base_z_without_flipping_xy(self):
        workplane = Workplane(
            origin=(0, 0, 0),
            x_point=(1, 0, 0),
            y_point=(0, -1, 0),
        )

        self.assertEqual(workplane.y_axis, (0, -1, 0))
        self.assertEqual(workplane.z_axis, (0, 0, 1))
        self.assertEqual(workplane.angle_handedness, -1.0)
        self.assertEqual(workplane.to_base(0, 0, 0.1), (0, 0, 0.1))

    def test_converts_base_positions_back_to_plane_coordinates(self):
        workplane = Workplane(
            origin=(1, 2, 3),
            x_point=(2, 2, 3),
            y_point=(1, 3, 3),
        )

        coordinates = workplane.to_plane((1.25, 2.5, 3.1))
        for actual, expected in zip(coordinates, (0.25, 0.5, 0.1)):
            self.assertAlmostEqual(actual, expected)

    def test_shifts_origin_z_without_changing_plane_axes(self):
        workplane = Workplane(
            origin=(1, 2, 3),
            x_point=(2, 2, 3),
            y_point=(1, 3, 3),
        )

        shifted = workplane.with_origin_z(2.5)

        self.assertEqual(shifted.origin, (1, 2, 2.5))
        self.assertEqual(shifted.x_point, (2, 2, 2.5))
        self.assertEqual(shifted.y_point, (1, 3, 2.5))
        self.assertEqual(shifted.x_axis, workplane.x_axis)
        self.assertEqual(shifted.y_axis, workplane.y_axis)

    def test_sets_normal_height_while_preserving_base_xy(self):
        workplane = Workplane(
            origin=(0, 0, 0),
            x_point=(1, 0, 1),
            y_point=(0, 1, 0),
        )

        point = workplane.to_base_xy_at_normal_height(2, 3, 0.5)

        self.assertEqual(point[:2], (2, 3))
        self.assertAlmostEqual(workplane.to_plane(point)[2], 0.5)

    def test_orthogonalizes_a_non_perpendicular_y_calibration_point(self):
        workplane = Workplane(
            origin=(0, 0, 0),
            x_point=(1, 0, 0),
            y_point=(1, 1, 0),
        )

        self.assertEqual(workplane.to_base(0, 1), (0, 1, 0))

    def test_rejects_collinear_calibration_points(self):
        with self.assertRaisesRegex(ValueError, "do not define a plane"):
            Workplane(
                origin=(0, 0, 0),
                x_point=(1, 0, 0),
                y_point=(2, 0, 0),
            )

    def test_rejects_invalid_points_and_non_finite_coordinates(self):
        with self.assertRaisesRegex(ValueError, "three finite coordinates"):
            Workplane(
                origin=(0, 0),
                x_point=(1, 0, 0),
                y_point=(0, 1, 0),
            )

        workplane = Workplane(
            origin=(0, 0, 0),
            x_point=(1, 0, 0),
            y_point=(0, 1, 0),
        )
        with self.assertRaisesRegex(ValueError, "must be finite"):
            workplane.to_base(float("nan"), 0)


if __name__ == "__main__":
    unittest.main()