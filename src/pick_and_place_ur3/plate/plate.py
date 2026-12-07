import numpy as np

class Plate():
    """Plate class for controlling the plate"""
    def __init__(self, length: float, width: float) -> None:
        self.tilt_x = 0.5
        self.tilt_y = 0.5
        self.vibrating = False

        self.length = length
        self.width = width

    def set_flat(self) -> None:
        self.tilt_x = 0.5
        self.tilt_y = 0.5

    def tilt_plate(self, tilt_x: float, tilt_y: float) -> None:
        self.tilt_x = np.clip(tilt_x, 0, 1)
        self.tilt_y = np.clip(tilt_y, 0, 1)

    def set_vibrate(self, mode: bool) -> None:
        self.vibrating = mode

    def pixel_to_position(self, pixel_x: int, pixel_y: int, image_width: int, image_height: int) -> tuple[float, float]:
        """Map a 180-degree-rotated image to short-side x and long-side y."""
        x = pixel_x / image_width * self.length
        y = pixel_y / image_height * self.width
        return x, y