"""Cut the OpenStreetMap map around the pins into a size that fits in one result.

The view draws places outside Japan only from this data and never asks for more.
Where a tile is missing, the view (map.html) enlarges a tile of a lower zoom.
"""

import base64
import functools
import gzip
import math
from collections.abc import Iterator, Sequence
from dataclasses import dataclass

from pinmap_mcp.cache import TileCache
from pinmap_mcp.geo import Point, in_japan
from pinmap_mcp.pmtiles import Archive, FormatError, read_varints, write_varint

# Rough size of the view and the space around the pins, as in HEIGHT and fitBounds in map.html
WIDTH, HEIGHT, PADDING = 720, 440, 44
# The first zoom must fit on phones too. If it depended on the width, the data would not match it
NARROW = 360
# Wide views must not have blank edges
WIDE = 1000
# Do not zoom in too far on a single place
MAX_FIRST_ZOOM = 15
# How many zooms past the data the view may enlarge it
STRETCH = 4
TILE = 256
# Coordinates in tiles (0 to 4096) are rounded to this, which is one pixel at the normal size.
# The deepest zoom is not rounded, because the view enlarges it
GRID = 8
# When tiles are downloaded on demand, stop after this many that do not fit
MAX_SKIPPED = 8


@dataclass(frozen=True)
class Detail:
    """How detailed the map is."""

    # Largest size of the data, in bytes of base64
    limit: int
    # Near the pins, include every n-th zoom
    step: int
    # For the zoomed-out map, use tiles this many zooms coarser than the normal size
    coarse: int


# LibreChat keeps up to 1 MB for one map (up to 4 MB with mcpAppSandbox.maxPersistedAppBytes).
# With quality and the default limit, it shows no map at all
DETAILS = {
    "performance": Detail(limit=350_000, step=2, coarse=2),
    "standard": Detail(limit=680_000, step=2, coarse=2),
    "quality": Detail(limit=3_000_000, step=1, coarse=0),
}


# ----- Make tiles smaller -----
# Format: https://github.com/mapbox/vector-tile-spec/blob/master/2.1/vector_tile.proto

# The attributes that the view uses. The original tiles have names in more than 30 languages
KEEP_KEYS = {
    b"kind", b"kind_detail", b"min_zoom", b"population_rank",
    b"name", b"name:ja", b"name:en", b"ref", b"ref:ja",
}  # fmt: skip
# The first zoom at which each layer is kept. The view never uses those with 99
LAYER_MIN_ZOOM = {b"pois": 99, b"landcover": 99, b"landuse": 11, b"buildings": 14}


def _fields(data: bytes) -> Iterator[tuple[int, int | bytes]]:
    """Split one Protocol Buffers message into numbers and values."""
    position, end = 0, len(data)

    def varint() -> int:
        nonlocal position
        value = shift = 0
        while True:
            byte = data[position]
            position += 1
            value |= (byte & 127) << shift
            if byte < 128:
                return value
            shift += 7

    while position < end:
        key = varint()
        kind = key & 7
        if kind == 0:
            yield key >> 3, varint()
        elif kind == 2:
            size = varint()
            yield key >> 3, data[position : position + size]
            position += size
        else:
            raise FormatError(f"unexpected wire type {kind}")


def _bytes_field(number: int, value: bytes) -> bytes:
    return write_varint(number << 3 | 2) + write_varint(len(value)) + value


def _number_field(number: int, value: int) -> bytes:
    return write_varint(number << 3) + write_varint(value)


def _coarsen(geometry: bytes, grid: int) -> bytes:
    """Round coordinates to multiples of grid and drop points that become equal."""
    numbers = read_varints(geometry)
    out: list[int] = []
    x = y = 0  # original position
    px = py = 0  # previous position after rounding
    index = 0
    while index < len(numbers):
        command, count = numbers[index] & 7, numbers[index] >> 3
        index += 1
        if command == 7:  # close the polygon
            out.append(command | count << 3)
            continue
        moves: list[int] = []
        for _ in range(count):
            dx, dy = numbers[index], numbers[index + 1]
            index += 2
            x += (dx >> 1) ^ -(dx & 1)
            y += (dy >> 1) ^ -(dy & 1)
            nx, ny = (x + grid // 2) // grid * grid, (y + grid // 2) // grid * grid
            mx, my = nx - px, ny - py
            if command == 2 and not (mx or my):
                continue
            moves += (mx << 1 ^ mx >> 31, my << 1 ^ my >> 31)
            px, py = nx, ny
        if moves:
            out += (command | len(moves) // 2 << 3, *moves)
    return b"".join(map(write_varint, out))


def _trim_layer(layer: bytes, zoom: int, grid: int) -> bytes | None:
    name = b""
    features, keys, values, others = [], [], [], []
    for number, value in _fields(layer):
        match number:
            case 1:
                name = value
            case 2:
                features.append(value)
            case 3:
                keys.append(value)
            case 4:
                values.append(value)
            case _ if isinstance(value, int):  # version and extent
                others.append(_number_field(number, value))
    if zoom < LAYER_MIN_ZOOM.get(name, 0):
        return None

    new_keys: dict[bytes, int] = {}
    new_values: dict[bytes, int] = {}
    out = [_bytes_field(1, name)]
    for feature in features:
        tags = b""
        parts = []
        for number, value in _fields(feature):
            if number == 2:
                pairs = read_varints(value)
                for key, item in zip(pairs[::2], pairs[1::2], strict=True):
                    if keys[key] in KEEP_KEYS:
                        tags += write_varint(new_keys.setdefault(keys[key], len(new_keys)))
                        tags += write_varint(new_values.setdefault(values[item], len(new_values)))
            elif number == 3:
                parts.append(_number_field(number, value))
            elif number == 4:
                parts.append(_bytes_field(number, _coarsen(value, grid) if grid > 1 else value))
        out.append(_bytes_field(2, _bytes_field(2, tags) + b"".join(parts)))
    out += [_bytes_field(3, key) for key in new_keys]
    out += [_bytes_field(4, value) for value in new_values]
    return b"".join(out + others)


def trim_tile(data: bytes, zoom: int, grid: int = 1) -> bytes:
    """Remove layers and attributes that the view does not use, and round coordinates to grid."""
    layers = (_trim_layer(layer, zoom, grid) for number, layer in _fields(data) if number == 3)
    return b"".join(_bytes_field(3, layer) for layer in layers if layer is not None)


@functools.lru_cache(maxsize=256)
def _packed(archive: Archive | TileCache, z: int, x: int, y: int) -> str | None:
    data = archive.tile(z, x, y)
    if data is None:
        return None
    return base64.b64encode(
        gzip.compress(trim_tile(data, z, GRID if z < archive.max_zoom else 1), mtime=0)
    ).decode()


# ----- Choose tiles -----


def _project(lat: float, lng: float) -> Point:
    """Position in a world of 1 x 1, with 0, 0 at the top left."""
    lat = max(-85.05, min(85.05, lat))
    return (lng + 180) / 360, (1 - math.asinh(math.tan(math.radians(lat))) / math.pi) / 2


def _unproject(x: float, y: float) -> Point:
    return math.degrees(math.atan(math.sinh(math.pi * (1 - 2 * y)))), x * 360 - 180


def _first_zoom(left: float, top: float, right: float, bottom: float) -> int:
    """The first zoom, at which all pins are visible."""
    zoom = MAX_FIRST_ZOOM
    for size, room in ((right - left, NARROW - 2 * PADDING), (bottom - top, HEIGHT - 2 * PADDING)):
        if size > 0:
            zoom = min(zoom, math.floor(math.log2(room / TILE / size)))
    return max(zoom, 2)


def _covering(z: int, center: Point, width: float, height: float) -> list[tuple[int, int, int]]:
    """Tiles that cover width x height around the center. Across the date line, x is out of range."""
    side = 1 << z
    xs = range(math.floor((center[0] - width / 2) * side), math.floor((center[0] + width / 2) * side) + 1)
    top, bottom = center[1] - height / 2, center[1] + height / 2
    ys = range(max(0, math.floor(top * side)), min(side - 1, math.floor(bottom * side)) + 1)
    # Nearest to the center first
    middle = (center[0] * side - 0.5, center[1] * side - 0.5)
    return sorted(((z, x, y) for x in xs for y in ys), key=lambda t: math.dist(t[1:], middle))


def cut_out(
    archive: Archive | TileCache, points: Sequence[Point], detail: Detail, japan: bool = False
) -> dict | None:
    """Make the map around the pins ready for the view.

    The points must fit on one map, with longitudes from unwrap.
    The map gets coarser away from the pins, and stops growing at the limit.
    With japan, OpenStreetMap replaces the GSI map in Japan, and the view reads that from the result.
    """
    spots = [_project(*point) for point in points]
    left, right = min(x for x, _ in spots), max(x for x, _ in spots)
    top, bottom = min(y for _, y in spots), max(y for _, y in spots)
    center = ((left + right) / 2, (top + bottom) / 2)
    deepest = archive.max_zoom
    zoom = min(_first_zoom(left, top, right, bottom), deepest + STRETCH - 1)

    # At the normal size, the view uses tiles of one zoom lower than its own zoom.
    # 1. What is visible after zooming out twice. Users cannot move the map out of this area
    outer = max(0, zoom - 2)
    base = min(deepest, max(0, outer - 1 - detail.coarse))
    pixels = TILE << outer
    tiles = _covering(base, center, WIDE / pixels, HEIGHT / pixels)
    side = 1 << base
    north, west = _unproject(min(x for _, x, _ in tiles) / side, min(y for *_, y in tiles) / side)
    south, east = _unproject((max(x for _, x, _ in tiles) + 1) / side, (max(y for *_, y in tiles) + 1) / side)
    # 2. The first look
    first = min(deepest, zoom - 1)
    pixels = TILE << zoom
    look = _covering(first, center, WIDTH / pixels, HEIGHT / pixels)
    # 3. After zooming in near the pins. Without japan, places there use the GSI map instead
    drawn = [spot for point, spot in zip(points, spots, strict=True) if japan or not in_japan(*point)]
    # On demand, every zoom is there under the pins, also between the zoomed-out map and the first look
    zooms = range(deepest, base, -1) if archive.on_demand else range(deepest, first, -detail.step)
    near = [[_covering(z, spot, 1 / (1 << z), 1 / (1 << z)) for spot in drawn] for z in zooms]
    # First the tiles right under every pin at all zooms, then their neighbors
    ranks = [
        [group[rank] for groups in reversed(near) for group in groups if rank < len(group)]
        for rank in range(4)
    ]
    # On demand, all zooms under the pins matter more than sharp edges of the first look
    parts = [ranks[0], look, *ranks[1:]] if archive.on_demand else [look, *ranks]
    tiles += [tile for part in parts for tile in part]

    chosen: dict[str, str] = {}
    size = skipped = 0
    # Across the date line, x starts again at 0
    for z, x, y in archive.available(list(dict.fromkeys((z, x % (1 << z), y) for z, x, y in tiles))):
        packed = _packed(archive, z, x, y)
        if packed is None:
            continue
        if size + len(packed) > detail.limit:
            skipped += 1
            if archive.on_demand and skipped >= MAX_SKIPPED:
                break
            continue
        chosen[f"{z}/{x}/{y}"] = packed
        size += len(packed)
        # Almost full: stop looking for tiles that still fit
        if detail.limit - size < 5_000:
            break
    if not chosen:
        return None
    data_zoom = max(int(key.split("/")[0]) for key in chosen)
    return {
        "tiles": chosen,
        "dataZoom": data_zoom,
        "firstZoom": zoom,
        "maxZoom": min(18, data_zoom + STRETCH),
        "bounds": [[south, west], [north, east]],
        "japan": japan,
    }
