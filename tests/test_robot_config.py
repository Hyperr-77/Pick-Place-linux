import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from pick_and_place_ur3.robot.robot import Robot, RobotConfig


class RobotConfigTests(unittest.TestCase):
    def create_config(self, calibration: dict[str, str] | None = None) -> RobotConfig:
        values = {
            "ip": "127.0.0.1",
            "pick_clearance": "0.04",
            "speed": "0.1",
            "acceleration": "0.2",
            "gripper_force": "1",
            "gripper_speed": "100",
            "gripper_open_size": "35",
        }
        if calibration is not None:
            values.update(calibration)
        return RobotConfig(values)

    def test_missing_calibration_fields_are_none_and_rejected(self):
        robot = Robot.__new__(Robot)
        robot.current_config = self.create_config()

        self.assertIsNone(robot.current_config.plate_pose)
        with self.assertRaisesRegex(ValueError, "not been calibrated"):
            robot._require_calibrated()

    def test_explicit_none_calibration_value_is_loaded(self):
        config = self.create_config({"plate_pose": "None"})

        self.assertIsNone(config.plate_pose)

    def test_saved_calibration_values_are_loaded(self):
        robot = Robot.__new__(Robot)
        robot.current_config = self.create_config(
            {
                "plate_pose": "(1, 2, 3, 4, 5, 6)",
                "bin_pose": "(6, 5, 4, 3, 2, 1)",
                "plate_height": "0.03",
                "plate_origin": "(0.1, 0.2)",
                "plate_angle": "0.5",
                "plate_handedness": "1",
            }
        )

        robot._require_calibrated()
        self.assertEqual(
            robot.current_config.plate_pose, (1.0, 2.0, 3.0, 4.0, 5.0, 6.0)
        )
        self.assertEqual(robot.current_config.plate_origin, (0.1, 0.2))


if __name__ == "__main__":
    unittest.main()
