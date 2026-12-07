# TODO

## Database class

- [X] Add a new bin table that holds a cluster and a bin position
- [X] Add an add_bin(center_x, center_y) function
- [X] Add a remove_bin(bin_id) function
- [X] Add a subscribe_bin(cluster_id) function
- [X] Add a unsubscribe_bin(cluster_id) function
- [X] Add a get_bin(cluster_id) function
- [X] Add a new UI table that holds a cluster id, a preview image, a full plate image, and a background image
- [X] Add a stream_ui() function that streams all UI preview images
- [X] Add an add_ui(cluster_id, prev_image, full_image, background_image) function
- [X] Add a remove_ui(ui_id) function
- [X] Add a get_ui(ui_id) function that gets all UI data for an id
- [X] Remove a cluster's bin assignment and saved UI images when deleting the cluster
- [X] Store each example's matching background image and migrate existing UI tables

## UI class

- [ ] Replace remaining placeholders with the full-window camera and database editing views
- [ ] Improve camera configuration and cluster management in the UI
- [X] Remove a cluster together with its bin assignment and UI data

## Robot class

- [ ] Implement all functions defined in documentation.md (found in older version of this project)
- [ ] Implement needed lower-level functions for the other functions to work
- [ ] Add the pixel_to_real_coordinate(pixel_x, pixel_y) function from documentation.md

## classify.py

- [X] Save preview and full-frame UI images when classification creates a cluster
- [X] Validate rectangle and feature-vector counts

## TODO.md

- [X] Update TODO.md to reflect completed database, UI, and classification work

## README.md

- [X] Finish the readme

## pyproject.toml

- [ ] Add project url from github when uploaded
