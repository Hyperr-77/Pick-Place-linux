import math
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path
from types import ModuleType
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from pick_and_place_ur3.robot import Robot, Workplane
from pick_and_place_ur3.robot.robot import calibrate_main


class FakeControl:
    def __init__(self, events: list) -> None:
        self.events = events
        self.connected = True

    def moveL(self, pose, speed, acceleration, asynchronous):
        self.events.append(("moveL", pose, speed, acceleration, asynchronous))
        return True

    def isConnected(self):
        return self.connected

    def disconnect(self):
        self.connected = False


class FakeReceive:
    def __init__(self, poses: list[list[float]]) -> None:
        self.poses = iter(poses)
        self.connected = True

    def getActualTCPPose(self):
        return next(self.poses)

    def isConnected(self):
        return self.connected

    def disconnect(self):
        self.connected = False


class FakeGripper:
    def __init__(self, events: list) -> None:
        self.events = events

    def activate(self):
        self.events.append(("activate",))
        return True

    def open(self):
        self.events.append(("open",))
        return True

    def close(self):
        self.events.append(("close",))
        return True


class RobotTests(unittest.TestCase):
    def setUp(self):
        self.temporary_directory = tempfile.TemporaryDirectory()
        directory = Path(self.temporary_directory.name)
        self.settings_path = directory / "settings.conf"
        self.config_path = directory / "config" / "robot.ini"
        self.settings_path.write_text(
            "[robot_config]\n"
            "ip = 127.0.0.1\n"
            "pick_height = 0.02\n"
            "rest_height = 0.1\n"
            "bin_height = 0.04\n"
            "pick_clearance = 0.04\n",
            encoding="utf-8",
        )

    def tearDown(self):
        self.temporary_directory.cleanup()

    def make_robot(self):
        robot = Robot(self.config_path)
        robot.initialize(self.settings_path)
        return robot

    def create_connected_robot(self):
        robot = self.make_robot()
        events = []
        robot._control = FakeControl(events)
        robot._receive = FakeReceive(
            [
                [0, 0, 0, 0, 1.57, 0],
                [0, 0, 0, 0, 1.57, 0],
                [0, 0, 0, 0, 1.57, 0],
                [0, 0, 0, 0, 1.57, 0],
            ]
        )
        robot._gripper = FakeGripper(events)
        return robot, events

    def test_initialize_persists_config_and_reloads_calibration(self):
        robot = self.make_robot()
        self.assertTrue(self.config_path.is_file())
        robot.workplane = Workplane(
            origin=(0.1, 0.2, 0.3),
            x_point=(0.2, 0.2, 0.3),
            y_point=(0.1, 0.3, 0.3),
        )
        robot.save_config()

        self.settings_path.write_text(
            "[robot_config]\n"
            "ip = 192.0.2.1\n"
            "pick_height = 0.9\n"
            "rest_height = 0.9\n"
            "bin_height = 0.9\n",
            encoding="utf-8",
        )
        restored = Robot(self.config_path)
        restored.initialize(self.settings_path)

        self.assertEqual(restored.current_config.ip, "127.0.0.1")
        self.assertEqual(restored.current_config.pick_height, 0.02)
        self.assertEqual(restored.config.pick_clearance, 0.04)
        self.assertEqual(restored.workplane.origin, (0.1, 0.2, 0.3))
        self.assertEqual(restored.workplane.x_point, (0.2, 0.2, 0.3))
        self.assertEqual(restored.workplane.y_point, (0.1, 0.3, 0.3))

    def test_stale_calibration_version_is_rejected(self):
        self.config_path.parent.mkdir(parents=True, exist_ok=True)
        self.config_path.write_text(
            "[robot_config]\n"
            "ip = 127.0.0.1\n"
            "pick_height = 0.02\n"
            "rest_height = 0.1\n"
            "bin_height = 0.04\n"
            "\n[workplane]\n"
            "calibration_version = 2\n"
            "origin = 0, 0, 0\n"
            "x_point = 1, 0, 0\n"
            "y_point = 0, 1, 0\n"
            "rest_pose = 0, 0, 0.1, 0, 0, 0\n",
            encoding="utf-8",
        )

        robot = Robot(self.config_path)
        robot.initialize(self.settings_path)

        self.assertIsNone(robot.workplane)
        self.assertIsNone(robot.rest_pose)

    def test_connects_rtde_and_activates_gripper(self):
        control = FakeControl([])
        receive = FakeReceive([])
        gripper = FakeGripper([])
        modules = {
            "rtde_control": ModuleType("rtde_control"),
            "rtde_receive": ModuleType("rtde_receive"),
        }
        modules["rtde_control"].RTDEControlInterface = lambda ip: control
        modules["rtde_receive"].RTDEReceiveInterface = lambda ip: receive

        with (
            patch.dict(sys.modules, modules),
            patch(
                "pick_and_place_ur3.robot.robot.RobotiqGripper",
                return_value=gripper,
            ),
        ):
            robot = self.make_robot()
            robot.connect()

        self.assertIn(("activate",), gripper.events)

    def test_get_plane_uses_surface_z_and_persists_rest_pose(self):
        robot, _ = self.create_connected_robot()
        robot._receive = FakeReceive(
            [
                [0, 0, 0, 0, 1.57, 0],
                [1, 0, 0, 0, 1.57, 0],
                [0, 1, 0, 0, 1.57, 0],
                [0.25, 0.25, 0.05, 0, 1.57, 0],
                [0.25, 0.25, 0.15, 0, 1.57, 0],
            ]
        )
        with patch("builtins.input"):
            plane = robot.get_plane()

        self.assertEqual(plane.origin, (0, 0, 0.05))
        self.assertEqual(plane.to_base(0.1, 0.2), (0.1, 0.2, 0.05))
        self.assertEqual(robot.config.pick_height, 0.0)
        self.assertAlmostEqual(robot.config.rest_height, 0.1)
        restored = Robot(self.config_path)
        restored.initialize(self.settings_path)
        self.assertEqual(restored.workplane.origin, (0, 0, 0.05))
        self.assertEqual(restored.workplane.x_point, (1, 0, 0.05))
        self.assertEqual(restored.workplane.y_point, (0, 1, 0.05))
        self.assertEqual(restored.config.pick_height, 0.0)
        self.assertAlmostEqual(restored.config.rest_height, 0.1)
        self.assertEqual(
            restored.rest_pose,
            (0.25, 0.25, 0.15, 0.0, 1.57, 0.0),
        )

    def test_get_tcp_pose_returns_current_base_frame_pose(self):
        robot, _ = self.create_connected_robot()

        self.assertEqual(
            robot.get_tcp_pose(),
            (0.0, 0.0, 0.0, 0.0, 1.57, 0.0),
        )

    def test_bin_capture_saves_tcp_xy_in_millimetres(self):
        database_path = Path(self.temporary_directory.name) / "database.sqlite"
        self.settings_path.write_text(
            "[file_paths]\n"
            f"robot_config = {self.config_path}\n"
            f"database = {database_path}\n"
            "\n[bin_config]\n"
            "bin_count = 1\n"
            "\n[robot_config]\n"
            "ip = 127.0.0.1\n"
            "pick_height = 0.02\n"
            "rest_height = 0.1\n"
            "bin_height = 0.4\n",
            encoding="utf-8",
        )
        control = FakeControl([])
        receive = FakeReceive([[0.512, 0.275, 0.5, 0, 1.57, 0]])
        gripper = FakeGripper([])
        modules = {
            "rtde_control": ModuleType("rtde_control"),
            "rtde_receive": ModuleType("rtde_receive"),
        }
        modules["rtde_control"].RTDEControlInterface = lambda ip: control
        modules["rtde_receive"].RTDEReceiveInterface = lambda ip: receive

        with (
            patch.dict(sys.modules, modules),
            patch(
                "pick_and_place_ur3.robot.robot.RobotiqGripper",
                return_value=gripper,
            ),
            patch.object(
                sys,
                "argv",
                [
                    "robot.py",
                    "--settings",
                    str(self.settings_path),
                    "--bin-id",
                    "1",
                ],
            ),
            patch("builtins.input"),
        ):
            calibrate_main()

        with sqlite3.connect(database_path) as connection:
            position = connection.execute(
                "SELECT x, y FROM bin_data WHERE id = 1"
            ).fetchone()
        self.assertEqual(position, (512.0, 275.0))

    def test_interactive_bin_capture_advances_and_stops_on_q(self):
        database_path = Path(self.temporary_directory.name) / "database.sqlite"
        self.settings_path.write_text(
            "[file_paths]\n"
            f"robot_config = {self.config_path}\n"
            f"database = {database_path}\n"
            "\n[bin_config]\n"
            "bin_count = 2\n"
            "\n[robot_config]\n"
            "ip = 127.0.0.1\n"
            "pick_height = 0.02\n"
            "rest_height = 0.1\n"
            "bin_height = 0.4\n",
            encoding="utf-8",
        )
        control = FakeControl([])
        receive = FakeReceive(
            [
                [0.512, 0.275, 0.5, 0, 1.57, 0],
                [0.444, 0.222, 0.5, 0, 1.57, 0],
            ]
        )
        gripper = FakeGripper([])
        modules = {
            "rtde_control": ModuleType("rtde_control"),
            "rtde_receive": ModuleType("rtde_receive"),
        }
        modules["rtde_control"].RTDEControlInterface = lambda ip: control
        modules["rtde_receive"].RTDEReceiveInterface = lambda ip: receive

        with (
            patch.dict(sys.modules, modules),
            patch(
                "pick_and_place_ur3.robot.robot.RobotiqGripper",
                return_value=gripper,
            ),
            patch.object(
                sys,
                "argv",
                [
                    "robot.py",
                    "--settings",
                    str(self.settings_path),
                    "--capture-bins",
                ],
            ),
            patch("builtins.input", side_effect=["", "q"]),
        ):
            calibrate_main()

        with sqlite3.connect(database_path) as connection:
            positions = connection.execute(
                "SELECT id, x, y FROM bin_data ORDER BY id"
            ).fetchall()
        self.assertEqual(positions, [(1, 512.0, 275.0), (2, None, None)])

    def test_pick_and_place_moves_in_order_and_commands_gripper(self):
        robot, events = self.create_connected_robot()
        robot.workplane = Workplane(
            origin=(1, 2, 0),
            x_point=(2, 2, 0),
            y_point=(1, 3, 0),
        )
        robot.rest_pose = (1, 2, 0.1, 0, 1.57, 0)

        robot.pick_and_place(0.1, 0.2, 0.7, 0.8)

        moves = [event[1] for event in events if event[0] == "moveL"]
        self.assertEqual(
            [pose[:3] for pose in moves],
            [
                [1.1, 2.2, 0.1],
                [1.1, 2.2, 0.02],
                [1.1, 2.2, 0.1],
                [1, 2, 0.1],
                [0.7, 0.8, 0.1],
                [0.7, 0.8, 0.04],
                [0.7, 0.8, 0.1],
                [1, 2, 0.1],
            ],
        )
        self.assertEqual([event[0] for event in events].count("open"), 2)
        self.assertEqual([event[0] for event in events].count("close"), 1)

    def test_pick_angle_rotates_only_pick_orientation(self):
        robot, events = self.create_connected_robot()
        robot.workplane = Workplane(
            origin=(0, 0, 0),
            x_point=(1, 0, 0),
            y_point=(0, 1, 0),
        )
        robot.rest_pose = (0, 0, 0.1, 0, math.pi, 0)

        robot.pick_and_place(0.1, 0.2, 0.7, 0.8, pick_angle=math.pi / 4)

        moves = [event[1] for event in events if event[0] == "moveL"]
        for pose in moves[:3]:
            self.assertAlmostEqual(pose[3], -math.pi * math.sin(math.pi / 8))
            self.assertAlmostEqual(pose[4], math.pi * math.cos(math.pi / 8))
            self.assertAlmostEqual(pose[5], 0.0)
        for pose in moves[3:]:
            self.assertAlmostEqual(pose[3], 0.0)
            self.assertAlmostEqual(pose[4], math.pi)
            self.assertAlmostEqual(pose[5], 0.0)

    def test_pick_and_place_requires_a_calibrated_plane(self):
        robot, _ = self.create_connected_robot()
        with self.assertRaisesRegex(RuntimeError, "Calibrate the workplane"):
            robot.pick_and_place(0.1, 0.2, 0.7, 0.8)

    def test_close_disconnects_all_interfaces(self):
        robot, _ = self.create_connected_robot()
        control = robot._control
        receive = robot._receive

        robot.close()

        self.assertFalse(control.connected)
        self.assertFalse(receive.connected)
        self.assertIsNone(robot._control)
        self.assertIsNone(robot._receive)
        self.assertIsNone(robot._gripper)


if __name__ == "__main__":
    unittest.main()
