# Pick & Place UR3

Pick & Place is a vision system for the UR3 robot arm. It uses MobileNetV2, OpenCV, and scikit-learn to find and classify objects, then sends them to the matching bin.

The project uses a custom tilting and vibrating plate to separate objects that are close together or stuck.

## Requirements

- Linux
- Python 3.10 or 3.11
- A USB or network camera
- A compatible UR3 robot
- A camera background image
- The camera, robot, plate, and database settings in `settings.conf`

## Install

1. Open a console in the project root.
2. Create and activate a Python virtual environment.
3. Install the project:

```bash
python -m pip install -e .
```

## How to run

1. Review `settings.conf` and change the camera, robot, vision, plate, and bin values for your setup.
2. Start the application:

```bash
client start
```

> [!NOTE]
> Existing settings and database files are not automatically deleted when paths in `settings.conf` change.

On first startup, robot connection and height settings are copied to the local
file configured by `file_paths.robot_config`. The saved workplane calibration
is stored there too. To recalibrate, run
`python -m pick_and_place_ur3.robot.robot --settings settings.conf` from the
project root. Update the local robot config file to change saved robot settings.

To stop the client, use:

```bash
client stop
```

## Settings

The `settings.conf` file contains:

- `file_paths`: locations for the camera and robot settings, database, and model.
- `camera_config`: camera number, image size, and crop area.
- `vision_config`: object detection and cluster matching values.
- `robot_config`: initial robot IP address, pick/rest/bin heights, pick
  clearance, speed, and acceleration.
- `plate_config`: plate size in metres.
- `bin_config`: number of available bins. Each database bin also needs robot-base
  X/Y coordinates in millimetres.

## Documentation

- [Camera](documentation/camera.md)
- [Database](documentation/database.md)
- [Plate](documentation/plate.md)
- [Robot](documentation/robot.md)
- [Vision](documentation/vision.md)

## License

Copyright (c) 2026 Tijn Klein Gunnewiek.

This project is licensed under the [PolyForm Noncommercial License 1.0.0](https://polyformproject.org). Anyone is welcome to view, run, and modify this code for personal, educational, or other non-commercial purposes, but commercial use and monetization are strictly prohibited without prior written permission.
