import cv2
import numpy as np

def detect_contours(segmented_image, min_contour_area: int, max_contour_area: int, min_size: int, max_size: int) -> tuple[list, list]:
    """Detect contours and only return the ones that fit the criteria"""
    contours, _ = cv2.findContours(segmented_image, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

    rectangles = []
    detected_contours = []
    for contour in contours:
        contour_area = cv2.contourArea(contour)
        rectangle = cv2.minAreaRect(contour)
        # Exclude contours that have unrealistic contour area
        if contour_area < min_contour_area or contour_area > max_contour_area:
            continue
        # Exclude contours that have unrealistic size
        if (
            not min_size <= rectangle[1][0] <= max_size
            or not min_size <= rectangle[1][1] <= max_size
        ):
            continue
        detected_contours.append(contour)
        rectangles.append(rectangle)

    return detected_contours, rectangles

def calculate_contour_average(contours: list) -> dict[str, int]:
    """Calculate the overall centerpoint of all contours"""
    if not contours:
        raise ValueError("At least one contour is required")
    merged_contours = np.vstack(contours)
    center_x = int(np.mean(merged_contours[:, 0, 0]))    
    center_y = int(np.mean(merged_contours[:, 0, 1]))
    return {"x": center_x, "y": center_y}