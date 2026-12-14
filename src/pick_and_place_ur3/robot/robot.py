import math
from ast import literal_eval
from configparser import ConfigParser
from dataclasses import MISSING, dataclass
from pathlib import Path
from typing import get_args, get_origin, get_type_hints

from rtde_control import RTDEControlInterface
from rtde_receive import RTDEReceiveInterface

from .robotiq_gripper_control import RobotiqGripper


@dataclass()
class RobotConfig:
    ip: str
    pick_clearance: float
    speed: float
    acceleration: float
    gripper_force: int
    gripper_speed: int
    gripper_open_size: int

    plate_pose: tuple[float, ...] | None = None
    bin_pose: tuple[float, ...] | None = None
    plate_height: float | None = None

    plate_origin: tuple[float, float] | None = None
    plate_angle: float | None = None
    plate_handedness: int | None = None

    def __init__(self, config: dict[str, str]) -> None:
        field_types = get_type_hints(RobotConfig)
        for key in RobotConfig.__dataclass_fields__:
            if not key in config:
                default = RobotConfig.__dataclass_fields__[key].default
                if default is not MISSING:
                    self.__setattr__(key, default)
                continue
            value = config[key]
            field_type = field_types[key]
            if (
                type(None) in get_args(field_type)
                and value.strip().casefold() == "none"
            ):
                self.__setattr__(key, None)
                continue
            value_type = next(
                (arg for arg in get_args(field_type) if arg is not type(None)),
                field_type,
            )
            if get_origin(value_type) is tuple:
                item_type = get_args(value_type)[0]
                value = tuple(item_type(item) for item in literal_eval(value))
            else:
                value = value_type(value)
            self.__setattr__(key, value)

    def validate(self) -> None:
        """Check if all configuration values are valid"""
        if self.pick_clearance < 0:
            raise ValueError("pick_clearance must be positive.")
        # if self.plate_pose[2] <= self.plate_height:
        #    raise ValueError("rest_height must be above pick_height.")
        if self.speed <= 0 or self.acceleration <= 0:
            raise ValueError("speed and acceleration must be positive.")
        if not (0 < self.gripper_speed <= 100 and 0 < self.gripper_force <= 100):
            raise ValueError(
                "gripper speed and force must be whole numbers between 0 and 101."
            )
        if self.gripper_open_size < 0:
            raise ValueError("gripper open size must be positive")

        # if self.plate_handedness is not None and self.plate_handedness not in (-1, 1):
        #    raise ValueError("Plate handedness can only be -1 or 1")


class Robot:
    def __init__(self, config_path: str, default_config_path: str) -> None:
        """Initialize robot configuration and state"""
        self.config_path: str = config_path
        self.config_parser: ConfigParser = ConfigParser()

        self.control: RTDEControlInterface | None = None
        self.receive: RTDEReceiveInterface | None = None
        self.gripper: RobotiqGripper | None = None
        self.current_config: RobotConfig

        try:
            self.load_config(config_path)
        except KeyError:
            print("Saved config is invalid, using default config")
            self.load_config(default_config_path)
            self.save_config(self.current_config)
        else:
            if self.config_parser.sections() != ["robot_config"]:
                self.save_config(self.current_config)

    def save_config(self, config: RobotConfig) -> None:
        """Save the current robot configuration to the config file"""
        config.validate()
        Path(self.config_path).parent.mkdir(parents=True, exist_ok=True)
        config_parser = ConfigParser()
        config_parser["robot_config"] = {
            key: str(getattr(config, key)) for key in RobotConfig.__dataclass_fields__
        }

        with open(self.config_path, "w") as f:
            config_parser.write(f)
        self.config_parser = config_parser

    def load_config(self, config_path: str) -> None:
        """Validate and load the saved robot configuration"""
        config_parser = ConfigParser()
        if not config_parser.read(config_path):
            raise KeyError(f"Could not read robot config: {config_path}")
        config = config_parser["robot_config"]

        if config is None:
            raise KeyError("Tried to load robot config but it doesn't exist.")

        self.current_config = RobotConfig(dict(config.items()))
        self.current_config.validate()
        self.config_parser = config_parser

        if self.gripper:
            self.gripper.set_force(self.current_config.gripper_force)
            self.gripper.set_speed(self.current_config.gripper_speed)

    def connect(self):
        if self.control is not None:
            raise RuntimeError("Robot is already connected.")

        self.control = RTDEControlInterface(self.current_config.ip)
        self.receive = RTDEReceiveInterface(self.current_config.ip)
        self.gripper = RobotiqGripper(self.control)
        if not self.gripper.activate():
            raise RuntimeError("Robotiq gripper activation failed.")

    def pick_and_place(
        self,
        x_plate: float,
        y_plate: float,
        x_bin: float,
        y_bin: float,
        pick_angle: float = 0.0,
    ):
        self._require_connected()
        self._require_calibrated()

        plate_rest_pose = self.current_config.plate_pose
        bin_rest_pose = self.current_config.bin_pose

        pick_pose = self._plate_pos_to_robot_pose(x_plate, y_plate, pick_angle)
        bin_pose = (x_bin, y_bin, *bin_rest_pose[2:])

        pick_rest_pose = list(pick_pose)
        pick_rest_pose[2] = plate_rest_pose[2]

        self._open_gripper()
        self._move(plate_rest_pose)
        self._move(pick_rest_pose)
        self._move(pick_pose)
        self._close_gripper()
        self._move(pick_rest_pose)
        self._move(plate_rest_pose)
        self._move(bin_rest_pose)
        print(bin_pose)
        self._move(bin_pose)
        self._open_gripper()
        self._move(bin_rest_pose)
        self._move(plate_rest_pose)

    def get_tcp_pose(self) -> tuple[float, ...]:
        """Return the current TCP pose in the robot base frame."""
        self._require_connected()
        pose = self.receive.getActualTCPPose()

        if len(pose) != 6:
            raise RuntimeError("RTDE returned an invalid TCP pose.")
        for value in pose:
            try:
                result = float(value)
            except (TypeError, ValueError) as error:
                raise ValueError("RTDE returned an invalid TCP pose.") from error
            if not math.isfinite(result):
                raise ValueError("RTDE returned an invalid TCP pose.")

        return pose

    def _move(self, pose: tuple[float, ...] | list[float]) -> None:
        self._require_connected()
        if not self.control.moveL(
            pose,
            self.current_config.speed,
            self.current_config.acceleration,
            False,
        ):
            raise RuntimeError(f"Robot rejected target pose: {pose}")

    def _open_gripper(self) -> None:
        self._require_connected()
        if not self.gripper.move(self.current_config.gripper_open_size):
            raise RuntimeError("Robotiq gripper failed to open.")

    def _close_gripper(self) -> None:
        self._require_connected()
        if not self.gripper.close():
            raise RuntimeError("Robotiq gripper failed to close.")

    def _plate_pos_to_robot_pose(
        self, x: float, y: float, angle: float
    ) -> tuple[float, ...]:
        o_x, o_y = self.current_config.plate_origin
        plate_angle = self.current_config.plate_angle
        handedness = self.current_config.plate_handedness

        y *= handedness
        total_angle = plate_angle + (angle * handedness) + math.pi / 2

        p_x = o_x + x * math.cos(plate_angle) - y * math.sin(plate_angle)
        p_y = o_y + x * math.sin(plate_angle) + y * math.cos(plate_angle)
        p_z = self.current_config.plate_height

        rx = math.pi * math.cos(total_angle / 2.0)
        ry = math.pi * math.sin(total_angle / 2.0)
        rz = 0.0

        return (p_x, p_y, p_z, rx, ry, rz)

    def _require_connected(self) -> None:
        if self.control is None or self.receive is None or self.gripper is None:
            raise ConnectionError("Connect to the robot before using it.")
        if not self.control.isConnected() or not self.receive.isConnected():
            raise ConnectionError("RTDE connection was lost.")

    def _require_calibrated(self) -> None:
        calibration_values = (
            self.current_config.plate_pose,
            self.current_config.bin_pose,
            self.current_config.plate_height,
            self.current_config.plate_origin,
            self.current_config.plate_angle,
            self.current_config.plate_handedness,
        )
        if any(value is None for value in calibration_values):
            raise ValueError("Robot has not been calibrated yet.")

    def close(self) -> None:
        if self.receive is not None:
            self.receive.disconnect()
            self.receive = None
        if self.control is not None:
            self.control.disconnect()
            self.control = None

        self.gripper = None
