"""Calculations on places: distance, whether they are in Japan, and groups that fit on one map."""

import math
from collections.abc import Sequence

type Point = tuple[float, float]  # latitude, longitude

# The longest distance between places on one map. Places farther apart go on separate maps
MAX_DISTANCE_KM = 150


def in_japan(lat: float, lng: float) -> bool:
    """Whether GSI has a detailed map there (roughly). Keep it equal to inJapan in map.html."""
    if not (20 <= lat <= 45.6 and 122.5 <= lng <= 154.5):
        return False
    # Leave out the coasts of Korea, China and Russia
    return not ((lat > 38.6 and lng < 139) or (lat > 34.9 and lng < 130.9) or (lat > 31.9 and lng < 128.2))


def distance_km(a: Point, b: Point) -> float:
    lat1, lat2 = math.radians(a[0]), math.radians(b[0])
    dlng = math.radians(b[1] - a[1])
    h = math.sin((lat2 - lat1) / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin(dlng / 2) ** 2
    return 2 * 6371 * math.asin(min(1, math.sqrt(h)))


def group_nearby(points: Sequence[Point]) -> list[list[int]]:
    """Split points into groups that fit on one map. Returns indexes, in the given order."""
    groups: list[list[int]] = []
    for index, point in enumerate(points):
        for group in groups:
            if all(distance_km(point, points[other]) <= MAX_DISTANCE_KM for other in group):
                group.append(index)
                break
        else:
            groups.append([index])
    return groups


def unwrap(points: Sequence[Point]) -> list[Point]:
    """Make longitudes continuous across the date line, near the first point (-179 becomes 181)."""
    base = points[0][1]
    return [(lat, lng - 360 * round((lng - base) / 360)) for lat, lng in points]
