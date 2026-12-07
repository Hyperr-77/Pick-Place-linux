import cv2
import numpy as np
import argparse
import configparser
import math
from pathlib import Path
from tflite_runtime.interpreter import Interpreter

import time

from .camera import Camera
from .database import Database
from .plate import Plate
from .robot import Robot
from .vision.segment import segment
from .vision.detect import detect_contours, detect_rectangles
from .vision.transform import transform_batch
from .vision.classify import classify_objects


SETTINGS_PATH = Path("settings.conf")


def start(args) -> None:
    print("Starting client...")

    settings_path = SETTINGS_PATH.resolve()
    settings_parser = configparser.ConfigParser()
    if not settings_parser.read(settings_path):
        raise FileNotFoundError(f"Could not read settings file: {settings_path}")

    paths = settings_parser["file_paths"]

    def configured_path(option: str) -> Path:
        path = Path(paths[option]).expanduser()
        if not path.is_absolute():
            path = settings_path.parent / path
        return path.resolve()

    model_path = configured_path("model")
    database_path = configured_path("database")
    camera_config_path = configured_path("camera_config")
    database_path.parent.mkdir(parents=True, exist_ok=True)
    camera_config_path.parent.mkdir(parents=True, exist_ok=True)

    robot_config = settings_parser["robot_config"]
    plate_config = settings_parser["plate_config"]
    vision_config = settings_parser["vision_config"]
    bin_count = settings_parser["bin_config"].getint("bin_count")
    if bin_count < 1:
        raise ValueError("bin_config.bin_count must be at least 1.")

    

    model = Interpreter(
        model_path=str(model_path),
        num_threads=4, # Optimal for raspberry pi
    )
    model.allocate_tensors()

    database = Database(str(database_path))
    database.ensure_bin_count(bin_count)

    cam = Camera(str(camera_config_path))
    plate = Plate(
        plate_config.getfloat("length"),
        plate_config.getfloat("width"),
    )
    robot = Robot(
        robot_config["ip"].strip("'\""),
        robot_config.getint("port"),
    )

    try:
        cam.initialize(str(settings_path))
        input_shape = model.get_input_details()[0]["shape"]
        crop_height, crop_width = int(input_shape[1]), int(input_shape[2])

        print("Waiting for camera calibration...")
        for _ in range(50):
            background = cam.getFrame()

        print("Camera calibrated.")
        input("Press Enter to start object detection...")

        print("Start detecting")
        while True:
            robot.wait_until_ready()
            for _ in range(20):
                frame = cam.getFrame()

            segmented = segment(
                frame,
                background,
                vision_config.getint("low", fallback=0),
                vision_config.getint("high", fallback=255)
            )

            detected = detect_contours(
                segmented,
                vision_config.getint("min_area", fallback=0),
                vision_config.getint("max_area", fallback=1000000)
            )

            #print(f"Detected objects: {len(detected)}")
            rectangles = detect_rectangles(detected)

            if len(detected) > 0:
                #print("Classifying detected objects...")
                pick_index = 0

                object_crops = []
                for contour in detected:
                    x, y, width, height = cv2.boundingRect(contour)
                    crop = frame[y:y + height, x:x + width]
                    if crop.size == 0:
                        raise ValueError("Detected contour produced an empty image crop")
                    object_crops.append(
                        cv2.resize(crop, (crop_width, crop_height), interpolation=cv2.INTER_AREA)
                    )

                transformed = transform_batch(object_crops, model)

                classified, _ = classify_objects(
                    transformed,
                    database,
                    vision_config.getfloat("default_eps", fallback=100),
                    rectangles,
                    frame,
                    background
                )

                draw_frame(frame, background, segmented, rectangles, classified)
                ((pixel_x, pixel_y), (width, height), angle) = rectangles[pick_index]

                x, y = plate.pixel_to_position(
                    pixel_x,
                    pixel_y,
                    frame.shape[1],
                    frame.shape[0],
                )
                print(
                    f"Object data:\ncluster: {classified[pick_index]}\n"
                    f"width={width:.4f} pixels, height={height:.4f} pixels\n"
                    f"x={x:.4f} m, y={y:.4f} m\n"
                    f"angle={angle:.4f} rad"
                )

                if width < height: angle -= 0 # Correct gripper angle
                if (width > 400) | (height > 400): #| ((width * height) > 70000):
                    continue

                if not (
                    0.0 <= x <= plate.length
                    and 0.0 <= y <= plate.width
                ):
                    #print(
                    #    f"Detected object maps outside the plate:\n"
                    #    f"width={width:.4f} pixels, height={height:.4f} pixels"
                    #    f"x={x:.4f} m, y={y:.4f} m\n"
                    #    f"angle={angle:.4f} rad"
                    #)
                    time.sleep(1)
                    continue

                # Get bin id 
                bin = database.get_bin(classified[pick_index])
                if bin == None:
                    bin_number = database.subscribe_bin(classified[pick_index])
                    if bin_number == -1: bin_number = bin_count
                else: bin_number = bin["id"]

                print(f"Sending object {classified[pick_index]} to bin {bin_number}\n")
                #print(
                #    f"Sending object {classified[pick_index]} to bin {bin_number}\n"
                #    f"width={width:.4f} pixels, height={height:.4f} pixels\n"
                #    f"x={x:.4f} m, y={y:.4f} m\n"
                #    f"angle={angle:.4f} rad"
                #)
                robot.pick_and_place(x, y, math.radians(angle), bin_number)
    finally:
        robot.close()
        if Camera.capture is not None:
            Camera.capture.release()
            Camera.capture = None

def stop(args: argparse._ArgumentGroup) -> None:
    print("Stopping client...")

def main():
    parser = argparse.ArgumentParser()
    subparsers = parser.add_subparsers(dest="command", required=True)

    start_parser = subparsers.add_parser(
        "start",
        help="Start the Pick&Place client"
    )
    start_parser.set_defaults(handler=start)

    stop_parser = subparsers.add_parser(
        "stop",
        help="Stop the Pick&Place client"
    )
    stop_parser.set_defaults(handler=stop)

    args = parser.parse_args()
    args.handler(args)
    return 0

def draw_frame(frame, background, segmented, rectangles, ids):
    if len(rectangles) != len(ids):
        raise ValueError("Rectangles and ids are not the same size")

    new_image = frame.copy()
    segmented_image = cv2.cvtColor(segmented, cv2.COLOR_GRAY2BGR)

    for i, rectangle in enumerate(rectangles):
        label = str(ids[i])
        corners = cv2.boxPoints(rectangle).astype(np.int32)
        cv2.polylines(new_image, [corners], True, (0, 150, 255), 2)
        center_x, center_y = np.round(rectangle[0]).astype(int)
        cv2.putText(
            new_image,
            label,
            (int(center_x), max(int(center_y) - 10, 0)),
            cv2.FONT_HERSHEY_SIMPLEX,
            1,
            (255, 0, 0),
            2
        )

    cv2.putText(segmented_image, "Segmented", (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 150, 255), 2)
    cv2.putText(new_image, "Output", (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 150, 255), 2)
    cv2.imwrite("temp3.jpg", new_image)
    #cv2.imshow("Output", np.hstack((segmented_image, new_image, background)))
    #key = cv2.waitKey(1) & 0xFF
    #return key not in (27, ord("q"), ord("Q"))
    return