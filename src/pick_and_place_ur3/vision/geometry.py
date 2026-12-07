import math


def centers_within(
    center: tuple[float, float],
    target: tuple[float, float],
    radius: float,
) -> bool:
    """Return whether two image-space centers are within the given radius."""
    return math.hypot(center[0] - target[0], center[1] - target[1]) <= radius
