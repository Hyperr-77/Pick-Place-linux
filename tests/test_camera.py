import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from pick_and_place_ur3.camera import Camera, CameraConfig

SETTINGS_PATH = "settings.conf"


def test_load_config_sets_current_config():
    cfg = "settings.conf"
    cam = Camera("/tmp/test_camera.ini")

    cam.initialize(cfg)
    
    assert cam.current_config == cfg

if __name__ == "__main__":
    test_load_config_sets_current_config()