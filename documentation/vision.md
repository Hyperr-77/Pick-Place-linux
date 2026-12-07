# Documentation for the vision modules

The functions in `src/pick_and_place_ur3/vision/` prepare camera images, find objects, read features from the model, and classify objects.

## segment.py

### `segment`

```python
def segment(image, background, low: int, high: int)
```

Compares a camera frame with a background image and returns a black-and-white mask. White pixels represent detected objects.

* `low`: Difference value required for weak object pixels.
* `high`: Difference value required for strong object pixels.

The function first keeps areas connected to strong differences, closes small holes, and removes very small areas.

## detect.py

### `detect_contours`

```python
def detect_contours(
    segmented_image,
    min_contour_area: int,
    max_contour_area: int
) -> list
```

Finds object outlines and keeps only those within the configured area limits.

### `detect_rectangles`

```python
def detect_rectangles(detected_contours: list) -> list
```

Creates the smallest possible rotated rectangle around each detected contour.

### `calculate_contour_average`

```python
def calculate_contour_average(contours: list) -> dict[str, int]
```

Returns the average center point as `{"x": ..., "y": ...}`.

* **Raises:**
  * `ValueError`: If no contours are provided.

## transform.py

### `transform_batch`

```python
def transform_batch(objects: list, model: Interpreter) -> list
```

Sends a batch of object images to the MobileNetV2 TensorFlow Lite model and returns one feature vector for each image.

If no objects are provided, the function returns an empty list.

## classify.py

### `classify_objects`

```python
def classify_objects(
    feature_vectors: list,
    database: Database,
    default_eps: float,
    rectangles: list,
    full_image,
    background_image
) -> tuple[list[int], list[int | None]]
```

Compares each feature vector with the stored clusters. A match uses an existing cluster; a different object creates a new cluster.

The function also saves preview and full images for a new cluster.

* **Returns:**
  * The first list contains the cluster id for each object.
  * The second list contains the assigned bin id for each object, or `None` if no bin is assigned.

* **Raises:**
  * `ValueError`: If rectangles, images, or feature-vector sizes do not match.
  * `RuntimeError`: If an image or database record cannot be saved.

## geometry.py

### `centers_within`

```python
def centers_within(
    center: tuple[float, float],
    target: tuple[float, float],
    radius: float
) -> bool
```

Returns `True` when two image positions are within `radius` pixels of each other.
