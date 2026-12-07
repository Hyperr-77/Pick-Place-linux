"""Capture a frame using the camera settings in ``settings.conf``."""

import configparser
from pathlib import Path

import cv2

from pick_and_place_ur3.camera import Camera

SETTINGS_PATH = Path("settings.conf")


def main() -> None:
    settings_path = SETTINGS_PATH.resolve()
    settings_parser = configparser.ConfigParser()
    if not settings_parser.read(settings_path):
        raise FileNotFoundError(f"Could not read settings file: {settings_path}")

    paths = settings_parser["file_paths"]
    camera_config_path = Path(paths["camera_config"]).expanduser()
    if not camera_config_path.is_absolute():
        camera_config_path = settings_path.parent / camera_config_path
    camera_config_path = camera_config_path.resolve()
    camera_config_path.parent.mkdir(parents=True, exist_ok=True)

    camera = Camera(str(camera_config_path))
    try:
        camera.initialize(str(settings_path))
        print(camera.current_config.crop_width, camera.current_config.crop_height)
        for _ in range(30):
            image = camera.getFrame()

        if not cv2.imwrite("temp.jpg", image):
            raise RuntimeError("Could not save temp.jpg")
    finally:
        if Camera.capture is not None:
            Camera.capture.release()
            Camera.capture = None


if __name__ == "__main__":
    main()