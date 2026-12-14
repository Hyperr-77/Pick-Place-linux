import configparser
import sys
import tempfile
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

    def test_initializing_from_defaults_writes_only_robot_section(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            directory = Path(temporary_directory)
            settings_path = directory / "settings.conf"
            settings_path.write_text(
                "[camera_config]\ncam_index = 0\n"
                "[robot_config]\n"
                "ip = 127.0.0.1\npick_clearance = 0.04\nspeed = 0.1\n"
                "acceleration = 0.2\ngripper_force = 1\ngripper_speed = 100\n"
                "gripper_open_size = 35\n"
                "[vision_config]\nlow = 30\n",
                encoding="utf-8",
            )
            config_path = directory / "robot.ini"
            robot = Robot(str(config_path), str(settings_path))

            parser = configparser.ConfigParser()
            parser.read(config_path)
            self.assertEqual(parser.sections(), ["robot_config"])

    def test_initializing_cleans_other_sections_from_saved_config(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            directory = Path(temporary_directory)
            config_path = directory / "robot.ini"
            config_path.write_text(
                "[robot_config]\n"
                "ip = 192.168.1.10\npick_clearance = 0.04\nspeed = 0.1\n"
                "acceleration = 0.2\ngripper_force = 1\ngripper_speed = 100\n"
                "gripper_open_size = 35\n"
                "[camera_config]\ncam_index = 0\n",
                encoding="utf-8",
            )
            robot = Robot(str(config_path), str(directory / "settings.conf"))

            parser = configparser.ConfigParser()
            parser.read(config_path)
            self.assertEqual(parser.sections(), ["robot_config"])
            self.assertEqual(parser["robot_config"]["ip"], "192.168.1.10")


if __name__ == "__main__":
    unittest.main()
