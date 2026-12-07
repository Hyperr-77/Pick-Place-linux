import sys
import socket
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from pick_and_place_ur3.robot import Robot


class FakeSocket:
    def __init__(self, chunks: list[bytes]) -> None:
        self.chunks = iter(chunks)
        self.sent: list[bytes] = []

    def recv(self, size: int) -> bytes:
        return next(self.chunks)

    def sendall(self, data: bytes) -> None:
        self.sent.append(data)

    def close(self) -> None:
        pass


class RobotTests(unittest.TestCase):
    def test_pick_and_place_handles_partial_robot_messages(self):
        robot = Robot.__new__(Robot)
        connection = FakeSocket(
            [
                b"p[1, 2, 0, 0, 0, 0]\r",
                b"\nREA",
                b"DY\n",
            ]
        )
        robot.connection = connection
        robot.listener = None
        robot.workobject = None
        robot._receive_buffer = ""
        robot._ready = False

        robot.pick_and_place(0.1, 0.2, 0.3, 1)

        self.assertEqual(connection.sent, [b"(1.2000, 2.1000, 1.8708, 1.0)\n"])

    def test_ready_without_workobject_does_not_send_motion(self):
        robot = Robot.__new__(Robot)
        connection = FakeSocket([b"READY\n"])
        robot.connection = connection
        robot.listener = None
        robot.workobject = None
        robot._receive_buffer = ""
        robot._ready = False

        with self.assertRaisesRegex(ValueError, "before a valid work object"):
            robot.pick_and_place(0.1, 0.2, 0.3, 1)

        self.assertEqual(connection.sent, [])

    def test_accepts_ur_connection_on_configured_port(self):
        robot = Robot("127.0.0.1", 0)
        controller = None
        try:
            port = robot.listener.getsockname()[1]
            controller = socket.create_connection(("127.0.0.1", port))
            controller.sendall(b"p[1, 2, 0, 0, 0, 0]\nREADY\n")

            robot.wait_until_ready()
            robot.pick_and_place(0.1, 0.2, 0.3, 1)

            self.assertEqual(
                controller.recv(1024),
                b"(1.2000, 2.1000, 1.8708, 1.0)\n",
            )
        finally:
            robot.close()
            if controller is not None:
                controller.close()


if __name__ == "__main__":
    unittest.main()
