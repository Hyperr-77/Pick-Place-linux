# Documentation for plate.py

This file contains information about the `Plate` class.

## Plate

```python
class Plate(length: float, width: float) -> Plate
```

Keeps the current tilt and vibration state for the physical plate. The `length` and `width` values are in metres.

### Attributes

| Name | Type | Description |
| :--- | :--- | :--- |
| `length` | `float` | Long side of the plate in metres. |
| `width` | `float` | Short side of the plate in metres. |
| `tilt_x` | `float` | Horizontal tilt from `0` to `1`. |
| `tilt_y` | `float` | Vertical tilt from `0` to `1`. |
| `vibrating` | `bool` | Whether vibration is enabled. |

### Methods

#### `set_flat`

```python
def set_flat(self) -> None
```

Sets both tilt values to `0.5`, which represents a flat position.

#### `tilt_plate`

```python
def tilt_plate(self, tilt_x: float, tilt_y: float) -> None
```

Changes both tilt values. Values below `0` become `0`, and values above `1` become `1`.

#### `set_vibrate`

```python
def set_vibrate(self, mode: bool) -> None
```

Turns vibration on or off.

#### `pixel_to_position`

```python
def pixel_to_position(
    self,
    pixel_x: int,
    pixel_y: int,
    image_width: int,
    image_height: int
) -> tuple[float, float]
```

Converts a position from a camera image into a position on the plate.
The image's top-left is the plate origin. Horizontal image coordinates map to
the plate's long-side X (`length`), and vertical image coordinates map to the
short-side Y (`width`).

* **Returns:**
  * `(x, y)` (`tuple[float, float]`): Plate position in metres.

`pixel_box_angle(corners, image_width, image_height)` returns the detected
rectangle's long-axis angle relative to plate X, in radians.

### Example Usage

```python
plate = Plate(length=0.44, width=0.243)
plate.set_flat()
plate.tilt_plate(0.8, 0.5)
plate.set_vibrate(True)

x, y = plate.pixel_to_position(960, 540, 1920, 1080)
```
