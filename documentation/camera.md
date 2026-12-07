# Documentation for camera.py

This file contains information about the classes, class methods and functions defined in camera.py.

## CameraConfig

```python
class CameraConfig(
    cam_index: int,
    cam_width: int,
    cam_height: int,
    crop_x: int,
    crop_y: int,
    crop_width: int,
    crop_height: int
) -> CameraConfig
```

Holds the in-memory camera configuration data.

> [!NOTE]
> This class uses `@dataclass(frozen=True)`. Its values cannot be changed after the configuration is created.

### Attributes

| Name | Type | Description |
| :--- | :--- | :--- |
| `cam_index` | `int` | Camera number passed to `cv2.VideoCapture()`. |
| `cam_width` | `int` | Camera frame width in pixels. |
| `cam_height` | `int` | Camera frame height in pixels. |
| `crop_x` | `int` | Horizontal position of the top-left corner of the cropped frame. |
| `crop_y` | `int` | Vertical position of the top-left corner of the cropped frame. |
| `crop_width` | `int` | Width of the cropped frame in pixels. |
| `crop_height` | `int` | Height of the cropped frame in pixels. |

---

### Methods

#### `validate`

```python
def validate(self) -> None
```

Checks that the camera number and frame and crop sizes are valid.

* **Returns:**
  * `None`
* **Raises:**
  * `ValueError`: If a number is negative or the crop is outside the camera frame.

---

### Example Usage

```python
config = CameraConfig(
    cam_index=0,
    cam_width=1920,
    cam_height=1080,
    crop_x=105,
    crop_y=140,
    crop_width=1715,
    crop_height=940,
)

config.validate()
```

## Camera

```python
class Camera(config_path: str) -> Camera
```

Reads and saves camera settings, opens the camera, and returns cropped frames.

### Attributes

| Name | Type | Description |
| :--- | :--- | :--- |
| `config_path` | `str` | File where camera settings are saved. |
| `config_parser` | `ConfigParser \| None` | Parser used to read and write settings. |
| `current_config` | `CameraConfig \| None` | Current validated camera settings. |
| `capture` | `cv2.VideoCapture \| None` | Open camera connection shared by Camera objects. |

---

### Methods

#### `initialize`

```python
def initialize(self, initial_config_path: str) -> None
```

Loads the first camera settings, saves them to `config_path`, and opens the camera.

* **Parameters:**
  * `initial_config_path` (`str`): Path to the settings file.

#### `save_config`

```python
def save_config(self, config: CameraConfig) -> None
```

Checks and saves a camera configuration.

* **Raises:**
  * `ValueError`: If the camera is not initialized or the configuration is invalid.

#### `load_config`

```python
def load_config(self, config_path: str) -> None
```

Loads and checks camera settings from a file.

* **Raises:**
  * `RuntimeError`: If the parser or camera configuration is missing.
  * `ValueError`: If a camera setting is invalid.

#### `apply_config`

```python
def apply_config(self) -> None
```

Closes the old camera connection and opens a new one with the current settings.

* **Raises:**
  * `RuntimeError`: If the camera cannot be opened or the requested format or size is not supported.

#### `getFrame`

```python
def getFrame(self) -> ndarray
```

Reads and returns one cropped camera frame.

* **Returns:**
  * `ndarray`: The cropped OpenCV image.
* **Raises:**
  * `RuntimeError`: If the camera is not initialized or no frame can be read.

#### Context manager

```python
with Camera(config_path) as camera_config:
    ...
```

Entering the context returns the current `CameraConfig`. Leaving the context applies the configuration. If an error occurred inside the context, the settings are not saved.

### Standalone camera program

Running `src/pick_and_place_ur3/camera.py` opens the configured camera, reads 30 frames, and saves the last frame as `temp.jpg`.

```python
from pick_and_place_ur3.camera import Camera

camera = Camera("camera.ini")
camera.initialize("settings.conf")
frame = camera.getFrame()
```