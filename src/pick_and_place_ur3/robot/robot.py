import argparse
import configparser
import math
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Sequence

from ..database import Database
from .robotiq_gripper_control import RobotiqGripper
from .workplane import Workplane


_WORKPLANE_CALIBRATION_VERSION = 3


@dataclass(frozen=True)
class RobotConfig:
    """Robot connection, motion, pick height, and idle/rest height settings."""

    ip: str
    pick_height: float
    rest_height: float
    bin_height: float
    pick_clearance: float = 0.1
    speed: float = 0.1
    acceleration: float = 0.2

    def validate(self) -> None:
        if not self.ip.strip():
            raise ValueError("Robot IP address must not be empty.")
        for name in (
            "pick_height",
            "rest_height",
            "bin_height",
            "pick_clearance",
            "speed",
            "acceleration",
        ):
            value = float(getattr(self, name))
            if not math.isfinite(value):
                raise ValueError(f"{name} must be a finite number.")
        if self.pick_clearance < 0:
            raise ValueError("pick_clearance must be non-negative.")
        if self.pick_height < 0:
            raise ValueError("pick_height must be non-negative.")
        if self.rest_height <= self.pick_height:
            raise ValueError("rest_height must be above pick_height.")
        if self.speed <= 0 or self.acceleration <= 0:
            raise ValueError("speed and acceleration must be positive.")


class Robot:
    """Controls RTDE motion and a Robotiq gripper for simple pick-and-place."""

    def __init__(self, config_path: str | Path) -> None:
        self.config_path = Path(config_path).expanduser()
        self.current_config: RobotConfig | None = None
        self._control = None
        self._receive = None
        self._gripper = None
        self.workplane: Workplane | None = None
        self.rest_pose: tuple[float, ...] | None = None

    @property
    def config(self) -> RobotConfig:
        return self._require_initialized()

    def initialize(self, initial_config_path: str | Path) -> None:
        """Load the saved robot config, or create it from the application defaults."""
        if self.config_path.is_file():
            self.load_config(self.config_path)
            return

        self.load_config(initial_config_path)
        self.save_config()

    def load_config(self, config_path: str | Path) -> None:
        """Load and validate robot settings and any saved workplane calibration."""
        parser = configparser.ConfigParser()
        config_path = Path(config_path).expanduser()
        if not parser.read(config_path):
            raise FileNotFoundError(f"Could not read robot config: {config_path}")
        if "robot_config" not in parser:
            raise ValueError(f"Missing [robot_config] section in {config_path}.")

        section = parser["robot_config"]
        try:
            config = RobotConfig(
                ip=section.get("ip", "").strip().strip("'\""),
                pick_height=section.getfloat("pick_height"),
                rest_height=section.getfloat("rest_height"),
                bin_height=section.getfloat("bin_height"),
                pick_clearance=section.getfloat("pick_clearance", fallback=0.1),
                speed=section.getfloat("speed", fallback=0.1),
                acceleration=section.getfloat("acceleration", fallback=0.2),
            )
        except (configparser.Error, ValueError) as error:
            raise ValueError(
                f"Invalid or missing robot setting in [robot_config] of {config_path}."
            ) from error
        config.validate()

        workplane = None
        rest_pose = None
        if "workplane" in parser:
            plane = parser["workplane"]
            if plane.getint("calibration_version", fallback=0) == (
                _WORKPLANE_CALIBRATION_VERSION
            ):
                points = tuple(
                    self._parse_point(plane.get(name, ""), name, config_path)
                    for name in ("origin", "x_point", "y_point")
                )
                workplane = Workplane(*points)
                saved_rest_pose = plane.get("rest_pose", "").strip()
                if saved_rest_pose:
                    rest_pose = self._parse_pose(saved_rest_pose, config_path)

        self.current_config = config
        self.workplane = workplane
        self.rest_pose = rest_pose

    def save_config(self) -> None:
        """Persist robot settings and the measured workplane, if calibrated."""
        if self.current_config is None:
            raise RuntimeError("Initialize the robot before saving its config.")

        config = self.current_config
        config.validate()
        parser = configparser.ConfigParser()
        parser["robot_config"] = {
            "ip": config.ip,
            "pick_height": str(config.pick_height),
            "rest_height": str(config.rest_height),
            "bin_height": str(config.bin_height),
            "pick_clearance": str(config.pick_clearance),
            "speed": str(config.speed),
            "acceleration": str(config.acceleration),
        }
        if self.workplane is not None:
            parser["workplane"] = {
                name: self._format_point(point)
                for name, point in (
                    ("origin", self.workplane.origin),
                    ("x_point", self.workplane.x_point),
                    ("y_point", self.workplane.y_point),
                )
            }
            parser["workplane"]["calibration_version"] = str(
                _WORKPLANE_CALIBRATION_VERSION
            )
            if self.rest_pose is not None:
                parser["workplane"]["rest_pose"] = self._format_point(
                    self.rest_pose
                )

        self.config_path.parent.mkdir(parents=True, exist_ok=True)
        with self.config_path.open("w", encoding="utf-8") as config_file:
            parser.write(config_file)

    def connect(self) -> None:
        """Connect to the robot and activate the Robotiq gripper."""
        config = self._require_initialized()
        if self._control is not None:
            raise RuntimeError("Robot is already connected.")

        from rtde_control import RTDEControlInterface
        from rtde_receive import RTDEReceiveInterface

        self._control = RTDEControlInterface(config.ip)
        self._receive = RTDEReceiveInterface(config.ip)
        self._gripper = RobotiqGripper(self._control)
        if not self._gripper.activate():
            raise RuntimeError("Robotiq gripper activation failed.")

    def get_plane(self) -> Workplane:
        """Calibrate plate axes, surface Z, pick height, and idle/rest TCP pose."""
        self._require_connected()

        points: list[Sequence[float]] = []
        prompts = (
            "Jog the TCP tip to the raised plate-edge corner (origin), "
            "then press Enter.",
            "Jog the TCP tip along the raised edge in positive workplane X, "
            "then press Enter.",
            "Return to the origin, then jog along positive workplane Y "
            "and press Enter.",
        )
        for prompt in prompts:
            input(prompt)
            pose = self.get_tcp_pose()
            points.append(pose[:3])

        input(
            "Place the TCP tip on the plate surface at the origin's X/Y, "
            "then press Enter. Its Z sets the plate origin height."
        )
        surface_pose = self.get_tcp_pose()
        workplane = Workplane(points[0], points[1], points[2]).with_origin_z(
            surface_pose[2]
        )
        pick_height = 0.0

        input(
            "Jog the TCP to the desired idle/rest position next to and above "
            "the plate, outside the camera's view. Set the gripper's reference "
            "angle for an object aligned with plate X, then press Enter."
        )
        rest_pose = self.get_tcp_pose()
        rest_height = workplane.to_plane(rest_pose[:3])[2]
        if rest_height <= pick_height:
            raise ValueError(
                f"The measured rest height ({rest_height:.4f} m) must be above "
                "the plate surface. Check the rest pose and calibration points."
            )

        config = replace(
            self._require_initialized(),
            pick_height=pick_height,
            rest_height=rest_height,
        )
        config.validate()
        self.workplane = workplane
        self.current_config = config
        self.rest_pose = rest_pose
        self.save_config()
        return self.workplane

    def get_tcp_pose(self) -> tuple[float, ...]:
        """Return the current TCP pose in the robot base frame."""
        self._require_connected()
        pose = self._receive.getActualTCPPose()
        if len(pose) != 6:
            raise RuntimeError("RTDE returned an invalid TCP pose.")
        return tuple(self._finite_value(value, "TCP pose") for value in pose)

    def pick_and_place(
        self,
        pick_x: float,
        pick_y: float,
        drop_x: float,
        drop_y: float,
        *,
        pick_angle: float = 0.0,
    ) -> None:
        """Pick from workplane coordinates and drop at base-frame X/Y.

        ``pick_height`` and ``rest_height`` are absolute workplane-normal
        offsets from the calibrated plate. The robot approaches both targets
        at rest height, rotates to the detected object angle for the pick,
        lowers to pick/drop height, then returns to its saved idle orientation
        and pose. ``pick_angle`` is radians relative to workplane X.
        ``bin_height`` is robot-base Z.
        """
        self._require_connected()
        workplane = self.workplane
        rest_pose = self.rest_pose
        if workplane is None:
            raise RuntimeError("Calibrate the workplane before moving the robot.")
        if rest_pose is None:
            raise RuntimeError("Calibrate the rest position before moving the robot.")
        config = self._require_initialized()

        drop_x = self._finite_value(drop_x, "drop_x")
        drop_y = self._finite_value(drop_y, "drop_y")
        pick_angle = self._finite_value(pick_angle, "pick_angle")
        rest_orientation = rest_pose[3:]
        pick_orientation = self._rotate_orientation_about_axis(
            rest_orientation,
            workplane.z_axis,
            pick_angle * workplane.angle_handedness,
        )

        pick = workplane.to_base(pick_x, pick_y, config.pick_height)
        pick_rest = workplane.to_base(pick_x, pick_y, config.rest_height)
        drop = (drop_x, drop_y, config.bin_height)
        drop_rest = workplane.to_base_xy_at_normal_height(
            drop_x,
            drop_y,
            config.rest_height,
        )
        if drop_rest[2] <= drop[2]:
            raise ValueError(
                "The calibrated rest height must be above the bin drop height."
            )

        self._open_gripper()
        self._move(pick_rest, pick_orientation)
        self._move(pick, pick_orientation)
        self._close_gripper()
        self._move(pick_rest, pick_orientation)
        self._move(rest_pose[:3], rest_pose[3:])
        self._move(drop_rest, rest_orientation)
        self._move(drop, rest_orientation)
        self._open_gripper()
        self._move(drop_rest, rest_orientation)
        self._move(rest_pose[:3], rest_pose[3:])

    def close(self) -> None:
        if self._receive is not None:
            self._receive.disconnect()
            self._receive = None
        if self._control is not None:
            self._control.disconnect()
            self._control = None
        self._gripper = None

    def _move(self, position: Sequence[float], orientation: Sequence[float]) -> None:
        config = self._require_initialized()
        pose = list(position) + list(orientation)
        if not self._control.moveL(
            pose,
            config.speed,
            config.acceleration,
            False,
        ):
            raise RuntimeError(f"Robot rejected target pose: {pose}")

    def _open_gripper(self) -> None:
        if not self._gripper.open():
            raise RuntimeError("Robotiq gripper failed to open.")

    def _close_gripper(self) -> None:
        if not self._gripper.close():
            raise RuntimeError("Robotiq gripper failed to close.")

    def _require_connected(self) -> None:
        if (
            self._control is None
            or self._receive is None
            or self._gripper is None
        ):
            raise ConnectionError("Connect to the robot before using it.")
        if not self._control.isConnected() or not self._receive.isConnected():
            raise ConnectionError("RTDE connection was lost.")

    def _require_initialized(self) -> RobotConfig:
        if self.current_config is None:
            raise RuntimeError("Initialize the robot configuration first.")
        return self.current_config

    @staticmethod
    def _finite_value(value: float, name: str) -> float:
        try:
            result = float(value)
        except (TypeError, ValueError) as error:
            raise ValueError(f"{name} must be a finite number.") from error
        if not math.isfinite(result):
            raise ValueError(f"{name} must be a finite number.")
        return result

    @classmethod
    def _rotate_orientation_about_axis(
        cls,
        orientation: Sequence[float],
        axis: Sequence[float],
        angle: float,
    ) -> tuple[float, float, float]:
        orientation = tuple(
            cls._finite_value(value, "orientation") for value in orientation
        )
        axis = tuple(cls._finite_value(value, "rotation axis") for value in axis)
        angle = cls._finite_value(angle, "pick_angle")
        if len(orientation) != 3 or len(axis) != 3:
            raise ValueError("Orientation and rotation axis must have 3 values.")
        if angle == 0:
            return orientation

        axis_length = math.sqrt(sum(component * component for component in axis))
        if axis_length <= 1e-12:
            raise ValueError("Rotation axis must be non-zero.")
        axis = tuple(component / axis_length for component in axis)

        orientation_length = math.sqrt(
            sum(component * component for component in orientation)
        )
        if orientation_length <= 1e-12:
            current = (1.0, 0.0, 0.0, 0.0)
        else:
            half_angle = orientation_length / 2
            scale = math.sin(half_angle) / orientation_length
            current = (
                math.cos(half_angle),
                orientation[0] * scale,
                orientation[1] * scale,
                orientation[2] * scale,
            )

        half_delta = angle / 2
        delta = (
            math.cos(half_delta),
            axis[0] * math.sin(half_delta),
            axis[1] * math.sin(half_delta),
            axis[2] * math.sin(half_delta),
        )
        w1, x1, y1, z1 = delta
        w2, x2, y2, z2 = current
        rotated = (
            w1 * w2 - x1 * x2 - y1 * y2 - z1 * z2,
            w1 * x2 + x1 * w2 + y1 * z2 - z1 * y2,
            w1 * y2 - x1 * z2 + y1 * w2 + z1 * x2,
            w1 * z2 + x1 * y2 - y1 * x2 + z1 * w2,
        )
        length = math.sqrt(sum(component * component for component in rotated))
        rotated = tuple(component / length for component in rotated)
        if rotated[0] < 0:
            rotated = tuple(-component for component in rotated)

        vector_length = math.sqrt(sum(component * component for component in rotated[1:]))
        if vector_length <= 1e-12:
            return tuple(2 * component for component in rotated[1:])
        rotation_angle = 2 * math.atan2(vector_length, rotated[0])
        return tuple(
            component * rotation_angle / vector_length
            for component in rotated[1:]
        )

    @staticmethod
    def _parse_point(value: str, name: str, config_path: Path) -> tuple[float, ...]:
        try:
            point = tuple(float(coordinate.strip()) for coordinate in value.split(","))
        except ValueError as error:
            raise ValueError(
                f"Invalid {name} workplane point in {config_path}."
            ) from error
        if len(point) != 3 or not all(math.isfinite(value) for value in point):
            raise ValueError(f"Invalid {name} workplane point in {config_path}.")
        return point

    @staticmethod
    def _parse_pose(value: str, config_path: Path) -> tuple[float, ...]:
        try:
            pose = tuple(float(coordinate.strip()) for coordinate in value.split(","))
        except ValueError as error:
            raise ValueError(f"Invalid rest pose in {config_path}.") from error
        if len(pose) != 6 or not all(math.isfinite(value) for value in pose):
            raise ValueError(f"Invalid rest pose in {config_path}.")
        return pose

    @staticmethod
    def _format_point(point: Sequence[float]) -> str:
        return ", ".join(format(value, ".17g") for value in point)


def calibrate_main() -> None:
    """Run a guided workplane calibration or capture a bin position."""
    parser = argparse.ArgumentParser(
        description="Calibrate the workplane or capture a bin position."
    )
    parser.add_argument(
        "--settings",
        default="settings.conf",
        help="Application settings file (default: settings.conf).",
    )
    parser.add_argument(
        "--bin-id",
        type=int,
        help="Capture one bin row instead of calibrating the workplane.",
    )
    parser.add_argument(
        "--capture-bins",
        action="store_true",
        help="Capture bins in order until all are done or you enter q.",
    )
    args = parser.parse_args()
    if args.capture_bins and args.bin_id is not None:
        raise ValueError("Choose either --capture-bins or --bin-id, not both.")

    settings_path = Path(args.settings).expanduser().resolve()
    settings = configparser.ConfigParser()
    if not settings.read(settings_path):
        raise FileNotFoundError(f"Could not read settings file: {settings_path}")
    if "file_paths" not in settings:
        raise ValueError(f"Missing [file_paths] section in {settings_path}.")

    def configured_path(option: str) -> Path:
        value = settings["file_paths"].get(option, "").strip()
        if not value:
            raise ValueError(f"Set file_paths.{option} in {settings_path}.")
        path = Path(value).expanduser()
        if not path.is_absolute():
            path = settings_path.parent / path
        return path.resolve()

    config_path = configured_path("robot_config")
    database = None
    bin_ids: list[int] = []
    if args.capture_bins or args.bin_id is not None:
        if args.bin_id is not None and args.bin_id < 1:
            raise ValueError("--bin-id must be at least 1.")
        if "bin_config" not in settings:
            raise ValueError(f"Missing [bin_config] section in {settings_path}.")
        database_path = configured_path("database")
        database_path.parent.mkdir(parents=True, exist_ok=True)
        database = Database(str(database_path))
        database.ensure_bin_count(settings["bin_config"].getint("bin_count"))
        with database as cursor:
            cursor.execute(
                "SELECT id, cluster_id, x, y FROM bin_data ORDER BY id"
            )
            rows = cursor.fetchall()
            print("Current bins (id, cluster_id, x_mm, y_mm):")
            for row in rows:
                print(tuple(row))
            bin_ids = [row["id"] for row in rows]
        if args.bin_id is not None and args.bin_id not in bin_ids:
            raise ValueError(f"No bin row found with id {args.bin_id}.")

    robot = Robot(config_path)
    robot.initialize(settings_path)
    try:
        robot.connect()
        if args.bin_id is None:
            if args.capture_bins:
                captured_count = 0
                for bin_id in bin_ids:
                    response = input(
                        f"Jog the TCP tip to the center of bin {bin_id} at a safe "
                        "height, then press Enter to capture (or q to stop): "
                    )
                    if response.strip().lower() in {"q", "quit", "stop"}:
                        print("Stopped bin capture.")
                        break
                    pose = robot.get_tcp_pose()
                    x_mm, y_mm = pose[0] * 1000.0, pose[1] * 1000.0
                    if database is None:
                        raise RuntimeError(
                            "Database was not initialized for bin capture."
                        )
                    if not database.update_bin_position(bin_id, x_mm, y_mm):
                        raise ValueError(f"No bin row found with id {bin_id}.")
                    print(
                        f"Saved bin {bin_id}: x={x_mm:.1f} mm, y={y_mm:.1f} mm."
                    )
                    captured_count += 1
                print(f"Captured {captured_count} bin position(s).")
            else:
                robot.get_plane()
                print(f"Workplane calibration saved to {config_path}.")
        else:
            input(
                f"Jog the TCP tip to the center of bin {args.bin_id} "
                "at a safe height, then press Enter."
            )
            pose = robot.get_tcp_pose()
            x_mm, y_mm = pose[0] * 1000.0, pose[1] * 1000.0
            if database is None:
                raise RuntimeError("Database was not initialized for bin capture.")
            if not database.update_bin_position(args.bin_id, x_mm, y_mm):
                raise ValueError(f"No bin row found with id {args.bin_id}.")
            print(
                f"Saved bin {args.bin_id} position: "
                f"x={x_mm:.1f} mm, y={y_mm:.1f} mm."
            )
    finally:
        robot.close()


if __name__ == "__main__":
    calibrate_main()
