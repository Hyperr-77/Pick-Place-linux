# Documentation for database.py

This file contains information about the `Database` class and how the project stores clusters, bins, and images.

## Database

```python
class Database(database_path: str) -> Database
```

Manages the SQLite database used by the application.

The database contains three tables:

- `clusters`: object groups and their matching settings.
- `bin_data`: robot bin positions and which cluster uses each bin.
- `ui_data`: preview, full-frame, and background images for a cluster.

### Attributes

| Name | Type | Description |
| :--- | :--- | :--- |
| `path` | `str` | Path to the SQLite database file. |
| `connection` | `sqlite3.Connection \| None` | Open database connection. |
| `cursor` | `sqlite3.Cursor \| None` | Cursor used to run database commands. |

### Opening and closing

`Database` can be used as a context manager:

```python
with Database("database.sqlite") as cursor:
    cursor.execute("SELECT * FROM clusters")
```

On a successful context, database changes are saved. On an error, database changes are cancelled.

## Cluster methods

| Method | Description |
| :--- | :--- |
| `add_cluster(vector, eps)` | Adds a feature vector and eps value, then returns the new cluster id. |
| `update_cluster(cluster_id, eps)` | Changes the eps value for a cluster. |
| `remove_cluster(cluster_id)` | Removes a cluster and its bin and UI records. |
| `get_cluster(cluster_id)` | Returns one cluster row or `None`. |
| `get_last_cluster_id()` | Returns the number of cluster rows. |
| `stream_clusters()` | Returns each cluster row one at a time. |

The eps value controls how similar a new object must be to belong to a cluster. It must be between `0` and `3`.

## Bin methods

| Method | Description |
| :--- | :--- |
| `add_bin(center_x, center_y)` | Adds a bin position in robot-base millimetres and returns its id. |
| `update_bin_position(bin_id, x, y)` | Updates a bin's robot-base X/Y position in millimetres. |
| `ensure_bin_count(bin_count)` | Creates empty bins until at least `bin_count` bins exist. |
| `remove_bin(bin_id)` | Removes a bin by id. |
| `get_bin(cluster_id)` | Returns the bin assigned to a cluster. |
| `subscribe_bin(cluster_id, max_bin_id=None)` | Assigns the cluster to the first available bin. |
| `unsubscribe_bin(cluster_id)` | Removes the cluster assignment from its bin. |

An empty bin has no cluster id. `subscribe_bin()` returns `0` when no empty bin is available.
For RTDE pick-and-place, each bin used by the client must also have non-null
`x` and `y` values. The client treats them as robot-base coordinates in
millimetres and converts them to metres for robot motion.
Run `client add_bins` to capture successive bin centers from the current TCP
pose. Press Enter to capture a bin and continue, or enter `q` to stop. The TCP
pose is reported in metres, but the captured X/Y values are stored in the
database in millimetres.

## UI image methods

| Method | Description |
| :--- | :--- |
| `add_ui(cluster_id, prev_image, full_image, background_image)` | Saves images for a cluster and returns the new UI row id. |
| `remove_ui(ui_id)` | Removes one UI image row. |
| `get_ui(ui_id)` | Returns one UI row or `None`. |
| `stream_ui()` | Returns all UI rows, ordered by cluster and row id. |

Images are stored as binary data (`BLOB`) and can be encoded or decoded by OpenCV.
