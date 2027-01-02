"""Read and write PMTiles, a single file that holds many map tiles.

Specification: https://github.com/protomaps/PMTiles/blob/main/spec/v3/spec.md
"""

import functools
import gzip
import struct
import zlib
from bisect import bisect_right
from collections.abc import Iterable, Iterator, Sequence
from dataclasses import dataclass, replace
from pathlib import Path
from typing import NamedTuple

HEADER_SIZE = 127
# The header and the root directory are always within this range
FIRST_READ = 16384
GZIP = 2
MVT = 1

_OFFSETS = struct.Struct("<11Q")


class FormatError(ValueError):
    pass


# What reading a file or a tile can raise when it is missing or broken. Broken data can fail anywhere
READ_ERRORS = (OSError, EOFError, ValueError, IndexError, zlib.error)


class Entry(NamedTuple):
    """One row of a directory. If run is 0, it points to another directory."""

    tile_id: int
    offset: int
    length: int
    run: int


@dataclass(frozen=True)
class Header:
    root_offset: int
    root_length: int
    metadata_offset: int
    metadata_length: int
    leaves_offset: int
    leaves_length: int
    data_offset: int
    data_length: int
    rest: bytes  # counts, compression, bounds and so on

    @property
    def max_zoom(self) -> int:
        return self.rest[29]

    @classmethod
    def parse(cls, data: bytes) -> "Header":
        if len(data) < HEADER_SIZE or data[:8] != b"PMTiles\x03":
            raise FormatError("not a PMTiles v3 file")
        header = cls(*_OFFSETS.unpack_from(data, 8)[:8], rest=data[72:HEADER_SIZE])
        # After three counts (24 bytes): clustered, directory compression, tile compression, tile type
        clustered, internal, compression, kind = header.rest[24:28]
        if (clustered, internal, compression, kind) != (1, GZIP, GZIP, MVT):
            raise FormatError("only clustered PMTiles with gzip and MVT are supported")
        return header

    def with_max_zoom(self, zoom: int) -> "Header":
        # 0 means that the counts are unknown
        return replace(self, rest=bytes(24) + self.rest[24:29] + bytes([zoom]) + self.rest[30:])

    def pack(self) -> bytes:
        numbers = (
            self.root_offset, self.root_length, self.metadata_offset, self.metadata_length,
            self.leaves_offset, self.leaves_length, self.data_offset, self.data_length,
        )  # fmt: skip
        return b"PMTiles\x03" + struct.pack("<8Q", *numbers) + self.rest


def first_tile_id(zoom: int) -> int:
    return (4**zoom - 1) // 3


def tile_id(z: int, x: int, y: int) -> int:
    """Tile number. Lower zooms come first, and tiles of one zoom follow a Hilbert curve."""
    side = 1 << z
    distance = 0
    step = side >> 1
    while step:
        right, down = int(x & step > 0), int(y & step > 0)
        distance += step * step * ((3 * right) ^ down)
        if not down:
            if right:
                x, y = side - 1 - x, side - 1 - y
            x, y = y, x
        step >>= 1
    return first_tile_id(z) + distance


def read_varints(data: bytes) -> list[int]:
    values = []
    value = shift = 0
    for byte in data:
        if byte < 128:
            values.append(value | byte << shift)
            value = shift = 0
        else:
            value |= (byte & 127) << shift
            shift += 7
    return values


def write_varint(value: int) -> bytes:
    out = bytearray()
    while value > 127:
        out.append(value & 127 | 128)
        value >>= 7
    out.append(value)
    return bytes(out)


def parse_directory(data: bytes) -> list[Entry]:
    values = read_varints(gzip.decompress(data))
    count = values[0]
    if len(values) != 1 + count * 4:
        raise FormatError("broken directory")
    deltas, runs, lengths, offsets = (values[1 + count * i : 1 + count * (i + 1)] for i in range(4))
    entries = []
    current = end = 0
    for index in range(count):
        current += deltas[index]
        # 0 means right after the previous data
        offset = end if offsets[index] == 0 and index else offsets[index] - 1
        end = offset + lengths[index]
        entries.append(Entry(current, offset, lengths[index], runs[index]))
    return entries


def pack_directory(entries: Iterable[Entry]) -> bytes:
    entries = list(entries)
    values = [len(entries)]
    values += [b.tile_id - a.tile_id for a, b in zip([Entry(0, 0, 0, 0), *entries], entries, strict=False)]
    values += [entry.run for entry in entries]
    values += [entry.length for entry in entries]
    values += [entry.offset + 1 for entry in entries]
    return gzip.compress(b"".join(map(write_varint, values)), mtime=0)


class Archive:
    """Read tiles one by one from a local PMTiles file. Safe to use from several threads."""

    # Whether tiles are downloaded when they are needed, as in cache.py
    on_demand = False

    def __init__(self, path: Path) -> None:
        self.path = path
        with path.open("rb") as file:
            start = file.read(FIRST_READ)
        self.header = Header.parse(start)
        root = self.header.root_offset
        self._root = parse_directory(start[root : root + self.header.root_length])
        self._leaf = functools.lru_cache(maxsize=16)(self._read_leaf)

    @property
    def max_zoom(self) -> int:
        return self.header.max_zoom

    def available(self, tiles: Sequence[tuple[int, int, int]]) -> Iterator[tuple[int, int, int]]:
        """The tiles that can be read now. Here they are all in the file."""
        return iter(tiles)

    def _read(self, offset: int, length: int) -> bytes:
        with self.path.open("rb") as file:
            file.seek(offset)
            data = file.read(length)
        if len(data) != length:
            raise FormatError("the file is shorter than expected")
        return data

    def _read_leaf(self, offset: int, length: int) -> list[Entry]:
        return parse_directory(self._read(self.header.leaves_offset + offset, length))

    def tile(self, z: int, x: int, y: int) -> bytes | None:
        """The uncompressed tile, or None if there is none."""
        wanted = tile_id(z, x, y)
        entries = self._root
        for _ in range(4):
            index = bisect_right(entries, wanted, key=lambda entry: entry.tile_id) - 1
            if index < 0:
                return None
            entry = entries[index]
            if entry.run:
                if wanted >= entry.tile_id + entry.run:
                    return None
                return gzip.decompress(self._read(self.header.data_offset + entry.offset, entry.length))
            entries = self._leaf(entry.offset, entry.length)
        raise FormatError("too many levels of directories")
