# Robot

The `Robot` class uses `ur_rtde` to move the UR3 and control a Robotiq gripper.
Its local configuration file stores connection and motion settings as well as
the calibrated workplane.

```python
robot = Robot("~/.config/pick-and-place-ur3/robot.ini")
robot.initialize("settings.conf")
robot.connect()
```

`initialize()` loads the local file if it exists. On the first run, it copies
the `[robot_config]` values from `settings.conf` and creates the local file.
Subsequent changes to robot settings should be made in that local file.

Heights and coordinates are in metres:

* `pick_height` is measured along the calibrated workplane normal.
* `rest_height` is the calibrated idle/rest height above the workplane. The
  robot uses it to approach pick and bin X/Y before lowering.
* `bin_height` is the drop height in the robot base frame.
* `speed` and `acceleration` configure RTDE linear moves. Validate these values
  for the robot and application before running.

All distances and speeds use metres and metres per second (or metres per second
squared for acceleration).

## Methods

### `connect()`

Creates RTDE control and receive interfaces, then activates the Robotiq gripper
using the provided `robotiq_gripper_control.py` helper and its URScript preamble.

### `get_plane()`

Prompts the operator to jog the TCP tip to the raised plate-edge corner
(origin), along positive X on the edge, then back to the origin and along
positive Y. It then prompts for the TCP tip on the plate surface at the
origin's X/Y; this capture's Z replaces the raised edge's Z to set the plate
origin. The X/Y axes and orientation from the edge points are preserved.

The surface capture sets `pick_height` to zero. Finally, jog to the desired
idle/rest position next to and above the plate, outside the camera's view. Set
the gripper's reference angle for an object aligned with plate X. Its full TCP
pose is saved, and its height along the plane normal sets `rest_height`. The
rest height must be above the plate surface. The calibration is saved locally
and loaded on the next run.

Run calibration again whenever the plate, robot, or TCP setup changes.

### `get_tcp_pose()`

Returns the current six-value TCP pose in the robot base frame. Position values
are in metres; the first three values are X, Y, and Z.

### Standalone calibration

Run this from the project root after installing the package. It connects to the
robot and prompts for the three raised-edge points, the surface Z point, and
the idle/rest pose, saving them to the `file_paths.robot_config` location in
`settings.conf`.

```bash
python -m pick_and_place_ur3.robot.robot --settings settings.conf
```

To capture a bin position, jog the TCP to the center of the bin at a safe
height, then run this command. For each bin, press Enter to capture its current
TCP pose and move on to the next listed bin; enter `q` to stop. Captured
base-frame X/Y values are converted to millimetres and saved to the matching
`bin_data` rows.

```bash
python -m pick_and_place_ur3.robot.robot --settings settings.conf --capture-bins
```

Use `--bin-id 1` instead to capture just one bin row. The client still uses
`bin_height` from the robot config for the drop Z coordinate.

The client also starts interactive calibration automatically if no complete
workplane and rest-pose calibration is available. The calibration file is
local to the machine and is not intended to be committed to source control.

### `pick_and_place(pick_x, pick_y, drop_x, drop_y, pick_angle=0)`

Moves to the pick point using workplane-relative `pick_x` and `pick_y`, then
moves to the drop point using robot-base-frame `drop_x` and `drop_y`. It
rotates to `pick_angle` (radians) relative to plate X for the pick, keeps the
calibrated reference orientation for dropping, and returns to the saved idle
pose after placing. The detected long axis of the object supplies this angle.

### `close()`

Disconnects the gripper and RTDE interfaces. Call it when finished, preferably
from a `finally` block.

## Workplane

`Workplane` defines a fixed coordinate frame from three TCP positions, all
measured in the robot base frame. Use a point for the origin, a second point
along the workplane's positive X direction, and a third point along positive Y.
The three points must not be collinear. Positive X/Y follow the captured
directions; positive height is oriented toward robot base +Z.

```python
from pick_and_place_ur3.robot import Workplane

plane = Workplane(
    origin=(0.4, 0.1, 0.2),
    x_point=(0.5, 0.1, 0.2),
    y_point=(0.4, 0.2, 0.2),
)

base_position = plane.to_base(x=0.15, y=0.08, z=0.02)
```

`to_base` returns `(x, y, z)` in the robot base frame. Its `x` and `y`
arguments are distances along the calibrated workplane axes; `z` is an optional
offset along the plane normal and does not change the plane orientation.
Coordinates use the same units as the measured TCP positions, normally metres.
`to_plane(point)` converts a robot-base position back to workplane-relative
coordinates. `to_base_xy_at_normal_height(x, y, height)` keeps robot-base X/Y
fixed and solves for base Z at the requested plane-normal height, which is used
for bin approach positions. `with_origin_z(z)` shifts the plane origin to a
measured surface Z without changing its calibrated X/Y axes.
