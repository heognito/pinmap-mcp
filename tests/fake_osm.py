"""A small fake world map, and a fake server that distributes it."""

import contextlib
import gzip
import json
import struct
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from pinmap_mcp.pmtiles import Entry, first_tile_id, pack_directory, tile_id, write_varint

KEY = "20260101.pmtiles"
ZOOM = 5


def field(number, value):
    if isinstance(value, int):
        return write_varint(number << 3) + write_varint(value)
    return write_varint(number << 3 | 2) + write_varint(len(value)) + value


def packed(*numbers):
    return b"".join(map(write_varint, numbers))


def geometry(*points, close=False):
    """Move to the first point and draw lines through the others."""
    numbers, x, y = [], 0, 0
    for index, (px, py) in enumerate(points):
        if index < 2:
            numbers.append(9 if index == 0 else 2 | (len(points) - 1) << 3)
        numbers += [((value << 1) ^ (value >> 31)) for value in (px - x, py - y)]
        x, y = px, py
    return packed(*numbers, *([15] if close else []))


def layer(name, features):
    keys, values, body = [], [], b""
    for kind, tags, geom in features:
        pairs = []
        for key, value in tags.items():
            key, value = key.encode(), field(1, value.encode())
            for items, item in ((keys, key), (values, value)):
                if item not in items:
                    items.append(item)
                pairs.append(items.index(item))
        body += field(2, field(2, packed(*pairs)) + field(3, kind) + field(4, geom))
    body = field(1, name.encode()) + body
    return (
        body
        + b"".join(field(3, key) for key in keys)
        + b"".join(field(4, v) for v in values)
        + field(5, 4096)
    )


SQUARE = geometry((0, 0), (4096, 0), (4096, 4096), (0, 4096), close=True)


def tile(name):
    """A tile full of land, with named roads."""
    road = {"kind": "highway", "name": name, "name:ja": "道", "name:fr": "Rue", "oneway": "yes"}
    return b"".join(
        field(3, item)
        for item in (
            layer("earth", [(3, {"kind": "earth"}, SQUARE)]),
            layer(
                "roads",
                [(2, road, geometry((0, y), (3, y + 1), (4096, y + 40))) for y in range(1, 4000, 256)],
            ),
            layer("pois", [(1, {"kind": "cafe"}, geometry((5, 5)))]),
        )
    )


def make_archive(zoom=ZOOM, leaf_size=100):
    """PMTiles in the same order as the real one: data, metadata, directories. Ocean tiles share data."""
    side = 1 << zoom
    names = {
        tile_id(z, x, y): f"{z}/{x}/{y}"
        for z in range(zoom + 1)
        for x in range(1 << z)
        for y in range(1 << z)
    }
    assert len(names) == first_tile_id(zoom + 1) and side
    data, entries, ocean = b"", [], None
    for number in range(len(names)):
        if number % 7 == 3:  # ocean
            if ocean is None:
                ocean = (len(data), len(gzip.compress(tile("ocean"), mtime=0)))
                data += gzip.compress(tile("ocean"), mtime=0)
            entries.append(Entry(number, *ocean, 1))
            continue
        item = gzip.compress(tile(names[number]), mtime=0)
        entries.append(Entry(number, len(data), len(item), 1))
        data += item
    leaves, root = b"", []
    for start in range(0, len(entries), leaf_size):
        leaf = pack_directory(entries[start : start + leaf_size])
        root.append(Entry(entries[start].tile_id, len(leaves), len(leaf), 0))
        leaves += leaf
    root, metadata, data_offset = pack_directory(root), gzip.compress(b"{}"), 16384
    end = data_offset + len(data)
    numbers = (127, len(root), end, len(metadata), end + len(metadata), len(leaves), data_offset, len(data))
    header = (
        b"PMTiles\x03" + struct.pack("<8Q", *numbers) + bytes(24) + bytes([1, 2, 2, 1, 0, zoom]) + bytes(25)
    )
    return (header + root).ljust(data_offset, b"\0") + data + metadata + leaves


@contextlib.contextmanager
def serve(archive, key=KEY):
    """The fake source. Set cut to close the connection once after that many bytes."""

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            if self.headers["User-Agent"].startswith("Python-urllib"):
                return self.send_error(403)
            if self.path == "/builds.json":
                body = json.dumps([{"key": server.key, "version": "4.15.2"}, {"key": "x", "version": "9"}])
                return self.reply(200, body.encode())
            etag = f'"{server.key}"'
            if self.path != f"/{server.key}":
                return self.send_error(404)
            if self.headers.get("If-Match", etag) != etag:
                return self.send_error(412)
            first, last = map(int, self.headers["Range"].removeprefix("bytes=").split("-"))
            server.ranges.append((first, last))
            self.reply(206, server.archive[first : last + 1], etag)

        def reply(self, status, body, etag=""):
            self.send_response(status)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("ETag", etag)
            self.end_headers()
            if server.cut is not None and len(body) > server.cut:
                body, server.cut = body[: server.cut], None
            self.wfile.write(body)

        def log_message(self, *_):
            pass

    class Server(ThreadingHTTPServer):
        # The default of 5 makes parallel connections wait for a second
        request_queue_size = 64

    server = Server(("127.0.0.1", 0), Handler)
    server.archive, server.key, server.ranges, server.cut = archive, key, [], None
    server.url = f"http://127.0.0.1:{server.server_port}/"
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        yield server
    finally:
        server.shutdown()
        server.server_close()
