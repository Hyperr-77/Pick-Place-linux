# Documentation for robot.py

This file contains information about the `Robot` class and the communication with the UR3.

## Robot

```python
class Robot(ip: str, port: int) -> Robot
```

Waits for the UR3 to connect, receives its work-object position, and sends object targets to the robot.

### Attributes

| Name | Type | Description |
| :--- | :--- | :--- |
| `ip` | `str` | IP address used in the URScript connection message. |
| `port` | `int` | Local TCP listener port. |
| `workobject` | `list[float] \| None` | UR position and rotation of the work object. |
| `connection` | `socket.socket \| None` | Connection to the UR3. |
| `listener` | `socket.socket \| None` | Local listener waiting for the UR3. |

The constructor starts a TCP listener on `0.0.0.0` and accepts the configured port only when the robot connects.

### Methods

#### `wait_until_ready`

```python
def wait_until_ready(self) -> None
```

Waits for the robot to connect and for it to send a valid work object followed by `READY`.

* **Raises:**
  * `ConnectionError`: If the robot disconnects or the listener is unavailable.
  * `ValueError`: If work-object data is missing or invalid.

#### `pick_and_place`

```python
def pick_and_place(
    self,
    x: float,
    y: float,
    angle: float,
    bin: int
) -> None
```

Converts an image-space position into the robot work-object frame and sends the target to the UR3.

* **Parameters:**
  * `x` (`float`): Horizontal target position.
  * `y` (`float`): Vertical target position.
  * `angle` (`float`): Object angle in radians.
  * `bin` (`int`): Destination bin number.

* **Raises:**
  * `ConnectionError`: If the listener or robot connection is unavailable.
  * `ValueError`: If the robot does not have a valid work object.

#### `rotvec_to_matrix`

```python
@staticmethod
def rotvec_to_matrix(rx: float, ry: float, rz: float) -> list[list[float]]
```

Converts a UR rotation vector into a 3 x 3 rotation matrix.

#### `close`

```python
def close(self) -> None
```

Closes the robot connection and listener.

### Context manager

```python
with Robot("192.168.1.20", 30000) as robot:
    robot.wait_until_ready()
    robot.pick_and_place(0.1, 0.2, 0.0, 3)
```

The listener is closed automatically when leaving the context.
