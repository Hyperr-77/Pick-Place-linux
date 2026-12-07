import math
import socket
import time
import paramiko
from dashboard_client import DashboardClient



class Robot:
    def __init__(self, ip: str, port: int) -> None:
        self.ip = ip
        self.port = port

        #self.dashboard = DashboardClient(ip)
        #self.dashboard.connect()
        
        self.workobject: list[float] | None = None
        self.address: tuple[str, int] | None = None
        self.connection: socket.socket | None = None
        self.listener: socket.socket | None = None
        self._receive_buffer = ""
        self._ready = False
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

    def wait_until_ready(self) -> None:
        """Wait until the robot has completed its current cycle and can accept a target."""
        if self.connection is None and self.listener is not None:
            print("Waiting for UR3 connection...")
            self.connection, self.address = self.listener.accept()
            print(f"UR3 connected from {self.address}")
        connection = self.connection
        if connection is None:
            raise ConnectionError("Robot listener is not available.")

        while not self._ready:
            raw_data = connection.recv(1024)
            if not raw_data:
                raise ConnectionError("Robot disconnected before sending READY.")

            self._receive_buffer += raw_data.decode("utf-8")
            while "\n" in self._receive_buffer:
                line, self._receive_buffer = self._receive_buffer.split("\n", 1)
                line = line.strip()
                if not line:
                    continue

                if "p[" in line:
                    try:
                        self.workobject = self._parse_workobject(line)
                    except ValueError:
                        self.workobject = None
                        print(f"Couldn't read work object: {line}")
                    continue

                if "READY" in line.upper():
                    if self.workobject is None:
                        raise ValueError(
                            "Robot sent READY before a valid work object was received."
                        )

                    self._ready = True
                    return

                print(f"Robot message: {line}")

    def pick_and_place(self, x: float, y: float, angle: float, bin: int) -> None:
        self.wait_until_ready()
        connection = self.connection
        if connection is None:
            raise ConnectionError("Robot listener is not available.")
        workobject = self.workobject
        if workobject is None:
            raise ValueError("Robot is ready without a valid work object.")

        rotation = self.rotvec_to_matrix(*workobject[3:])
        x_target = workobject[0] + rotation[0][1] * x + rotation[0][0] * y
        y_target = workobject[1] + rotation[1][1] * x + rotation[1][0] * y
        angle_total = math.atan2(rotation[1][1], rotation[0][1]) + angle

        answer = (
            f"({x_target:.4f}, {y_target:.4f}, "
            f"{angle_total:.4f}, {float(bin):.1f})\n"
        )
        connection.sendall(answer.encode("utf-8"))
        self._ready = False
        print(f"READY received -> sent to robot: {answer.strip()}")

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
