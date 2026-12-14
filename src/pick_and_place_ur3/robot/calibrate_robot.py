import math

from .robot import Robot


def calibrate_robot(robot: Robot) -> None:
    """Calibrate robot plate axes, pick height, and idle/rest poses."""

    robot._close_gripper()

    input(
        "\n[1/6] Bin rest position\n"
        "Move the gripper tip to the desired rest position above the bins.\n"
        "This position also sets the drop height.\n\n"
        "Press Enter to record this position..."
    )

    bin_pose = robot.get_tcp_pose()

    input(
        "\n[2/6] Plate rest position\n"
        "Move the gripper tip to the desired rest position above the plate.\n"
        "Keep it outside the camera's view.\n\n"
        "Press Enter to record this position..."
    )

    plate_pose = robot.get_tcp_pose()

    input(
        "\n[3/6] Plate origin\n"
        "Move the gripper tip to the plate's top-left corner, as seen by the camera.\n"
        "Only the x and y coordinates are used; the height does not matter.\n\n"
        "Press Enter to record this position..."
    )

    plate_origin = robot.get_tcp_pose()[0:2]

    input(
        "\n[4/6] Positive x direction\n"
        "Move the gripper tip along the raised edge in the positive x direction.\n"
        "Choose a point as far from the origin as practical for better accuracy.\n\n"
        "Press Enter to record this position..."
    )

    plate_x_dir = robot.get_tcp_pose()[0:2]

    input(
        "\n[5/6] Positive y direction\n"
        "Move the gripper tip from the origin in the positive y direction.\n"
        "This point is used to determine the plate orientation.\n\n"
        "Press Enter to record this position..."
    )

    plate_y_dir = robot.get_tcp_pose()[0:2]

    input(
        "\n[6/6] Plate surface height\n"
        "With the gripper closed, move the tip to the plate surface.\n"
        "Raise it slightly if needed to avoid scraping; this sets the pick height.\n\n"
        "Press Enter to record this height..."
    )

    plate_height = robot.get_tcp_pose()[2]

    vxx = plate_x_dir[0] - plate_origin[0]
    vxy = plate_x_dir[1] - plate_origin[1]
    vyx = plate_y_dir[0] - plate_origin[0]
    vyy = plate_y_dir[1] - plate_origin[1]

    plate_angle = math.atan2(vxy, vxx)
    cross = (vxx * vyy) - (vxy * vyx)
    plate_handedness = 1 if cross >= 0 else -1

    robot.current_config.plate_pose = plate_pose
    robot.current_config.bin_pose = bin_pose
    robot.current_config.plate_height = plate_height

    robot.current_config.plate_origin = plate_origin[0], plate_origin[1]
    robot.current_config.plate_angle = plate_angle
    robot.current_config.plate_handedness = plate_handedness

    robot.save_config(robot.current_config)
