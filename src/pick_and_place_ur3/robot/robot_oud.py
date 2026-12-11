import math
import socket
import time
import paramiko
from rtde_control import RTDEControlInterface as RTDEControl
from rtde_receive import RTDEReceiveInterface as RTDEReceive
from dashboard_client import 

class Robot:
    def __init__(self, ip: str, port: int) -> None:
        self.ip = ip
        self.port = port

        self.control = RTDEControl(ip)
        self.receive = RTDEReceive(ip)
        
        self.workobject: list[float] | None = None
        self.address: tuple[str, int] | None = None
        self.connection: socket.socket | None = None
        self.listener: socket.socket | None = None
        self._receive_buffer = ""
        self._pending_messages: list[str] = []
        self._done = False
        if not 0 <= self.port <= 65535:
            raise ValueError(f"Invalid robot listener port: {self.port}")

        self.listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        try:
            self.listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            self.listener.bind(("0.0.0.0", self.port))
            self.listener.listen(1)
        except OSError:
            self.listener.close()
            self.listener = None
            raise

        listening_port = self.listener.getsockname()[1]
        print(
            f"Listening for UR3 on port {listening_port}; "
            f"URScript should socket_open('{self.ip}', {listening_port})"
        )

        try:
            print("Waiting for UR3 connection...")
            self.connection, self.address = self.listener.accept()
            print(f"UR3 connected from {self.address}")
            self.wait_until("READY")
            self.workobject = self.get_workobject()
        except (OSError, ValueError):
            self.close()
            raise

    @staticmethod
    def rotvec_to_matrix(rx: float, ry: float, rz: float) -> list[list[float]]:
        """Translate a UR rotation vector into a 3x3 rotation matrix."""
        angle = math.sqrt(rx**2 + ry**2 + rz**2)
        if angle < 1e-6:
            return [
                [1.0, 0.0, 0.0],
                [0.0, 1.0, 0.0],
                [0.0, 0.0, 1.0],
            ]

        ux, uy, uz = rx / angle, ry / angle, rz / angle
        cosine = math.cos(angle)
        sine = math.sin(angle)
        complement = 1.0 - cosine
        return [
            [
                complement * ux * ux + cosine,
                complement * ux * uy - sine * uz,
                complement * ux * uz + sine * uy,
            ],
            [
                complement * ux * uy + sine * uz,
                complement * uy * uy + cosine,
                complement * uy * uz - sine * ux,
            ],
            [
                complement * ux * uz - sine * uy,
                complement * uy * uz + sine * ux,
                complement * uz * uz + cosine,
            ],
        ]

    @staticmethod
    def _parse_workobject(line: str) -> list[float] | None:
        start = line.find("p[")
        if start == -1:
            return None

        end = line.find("]", start + 2)
        if end == -1:
            raise ValueError(f"Incomplete work object received: {line}")

        values = [float(value.strip()) for value in line[start + 2 : end].split(",")]
        if len(values) != 6 or not all(math.isfinite(value) for value in values):
            raise ValueError(f"Invalid work object received: {line}")
        return values

    def wait_until(self, text: str) -> None:
        """Wait until a line from the robot contains the requested text."""
        connection = self.connection
        if connection is None:
            raise ConnectionError("Robot is not connected.")

        while True:
            line = self._read_line(connection)
            if self.workobject is None:
                self._pending_messages.append(line)
            if text.casefold() in line.casefold():
                self._done = True
                return
            print(f"Robot message: {line}")

    def get_workobject(self) -> list[float]:
        """Read and return the work object sent by the robot."""
        for line in self._pending_messages:
            workobject = self._parse_workobject(line)
            if workobject is not None:
                self.workobject = workobject
                self._pending_messages.clear()
                return workobject
        self._pending_messages.clear()

        connection = self.connection
        if connection is None:
            raise ConnectionError("Robot is not connected.")

        while True:
            line = self._read_line(connection)
            workobject = self._parse_workobject(line)
            if workobject is not None:
                self.workobject = workobject
                return workobject
            print(f"Robot message: {line}")

    def _read_line(self, connection: socket.socket) -> str:
        while "\n" not in self._receive_buffer:
            raw_data = connection.recv(1024)
            if not raw_data:
                raise ConnectionError("Robot disconnected before sending the expected data.")
            self._receive_buffer += raw_data.decode("utf-8")

        line, self._receive_buffer = self._receive_buffer.split("\n", 1)
        return line.strip()

    def pick_and_place(self, x: float, y: float, angle: float, bin: int) -> None:
        connection = self.connection
        if connection is None:
            raise ConnectionError("Robot listener is not available.")
        workobject = self.workobject
        if workobject is None:
            raise ValueError("Did not get a valid work object.")

        rotation = self.rotvec_to_matrix(*workobject[3:])
        x_target = workobject[0] + rotation[0][1] * x + rotation[0][0] * y
        y_target = workobject[1] + rotation[1][1] * x + rotation[1][0] * y
        angle_total = math.atan2(rotation[1][1], rotation[0][1]) + angle

        answer = (
            f"({x_target:.4f}, {y_target:.4f}, "
            f"{angle_total:.4f}, {float(bin):.1f})\n"
        )
        connection.sendall(answer.encode("utf-8"))
        self._done = False
        print(f"READY received -> sent to robot: {answer.strip()}")
        self.wait_until("READY")

    def start(self) -> None:
        print("Starting robot...")
        self.dashboard.powerOn()
        self.dashboard.brakeRelease()

        time.sleep(2)

        self.dashboard.loadURP("PickAndPlace Boaz.urp")
        self.dashboard.play()


    def pick_and_place2(self, x: float, y: float, angle: float, bin: int) -> None:
        return

    def close(self) -> None:
        if self.connection is not None:
            self.connection.close()
            self.connection = None
        if self.listener is not None:
            self.listener.close()
            self.listener = None

    def __enter__(self) -> "Robot":
        return self

    def __exit__(self, exc_type, exc_value, traceback) -> None:
        self.close()
