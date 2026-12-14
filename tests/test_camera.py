import configparser
import sys
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from pick_and_place_ur3.camera import Camera, CameraConfig


def write_settings(path: Path) -> None:
    path.write_text(
        "[file_paths]\ncamera_config = camera.ini\n"
        "[camera_config]\n"
        "cam_index = 0\ncam_width = 1920\ncam_height = 1080\n"
        "crop_x = 10\ncrop_y = 20\ncrop_width = 1000\ncrop_height = 800\n"
        "[robot_config]\nip = 127.0.0.1\n",
        encoding="utf-8",
    )


def test_initialize_loads_saved_camera_config_and_writes_only_camera_section(
    tmp_path,
):
    settings_path = tmp_path / "settings.conf"
    write_settings(settings_path)
    camera_path = tmp_path / "camera.ini"
    camera_path.write_text(
        "[camera_config]\n"
        "cam_index = 0\ncam_width = 1920\ncam_height = 1080\n"
        "crop_x = 30\ncrop_y = 40\ncrop_width = 900\ncrop_height = 700\n"
        "[robot_config]\nip = 10.0.0.1\n",
        encoding="utf-8",
    )
    camera = Camera(str(camera_path))

    with patch.object(Camera, "apply_config"):
        camera.initialize(str(settings_path))

    assert camera.current_config == CameraConfig(0, 1920, 1080, 30, 40, 900, 700)
    parser = configparser.ConfigParser()
    parser.read(camera_path)
    assert parser.sections() == ["camera_config"]


def test_initialize_creates_camera_only_file_from_defaults(tmp_path):
    settings_path = tmp_path / "settings.conf"
    write_settings(settings_path)
    camera_path = tmp_path / "camera.ini"
    camera = Camera(str(camera_path))

    with patch.object(Camera, "apply_config"):
        camera.initialize(str(settings_path))

    parser = configparser.ConfigParser()
    parser.read(camera_path)
    assert parser.sections() == ["camera_config"]
    assert parser["camera_config"]["crop_x"] == "10"
