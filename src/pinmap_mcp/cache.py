"""Downloads only the tiles of the maps that are shown, and deletes them when nobody uses them.

Used with --osm-download on-demand, instead of the file with the whole world in store.py.
Each tile is one file, <z>/<x>/<y>.mvt.gz, as it is at the source. Its modification time is the last use.
"""

import gzip
import http.client
import logging
import os
import tempfile
import threading
import time
import zlib
from array import array
from bisect import bisect_right
from collections.abc import Iterator, Sequence
from concurrent.futures import ThreadPoolExecutor, wait
from functools import lru_cache
from pathlib import Path

from pinmap_mcp.pmtiles import FIRST_READ, Entry, Header, parse_directory, tile_id
from pinmap_mcp.store import DownloadError, SourceChanged, newest_build, read_range

logger = logging.getLogger(__name__)

type Tile = tuple[int, int, int]  # zoom, x, y

DAY = 24 * 60 * 60
SUFFIX = ".mvt.gz"
PART = ".part"
# Parallel downloads
WORKERS = 8
# Clients stop waiting for a tool after 30 to 60 seconds. After this time, use what is there
BUDGET = 20
# Seconds for one request
TIMEOUT = 10
# Do not ask the source again for this long after it could not be reached
RETRY_AFTER = 60


class _Directory:
    """Rows of a directory in little memory. One directory of the source has about 60,000."""

    def __init__(self, data: bytes) -> None:
        entries = parse_directory(data)
        self._columns = [array("Q", column) for column in zip(*entries, strict=True)]

    def find(self, wanted: int) -> Entry | None:
        """The last row that starts at or before the wanted tile."""
        index = bisect_right(self._columns[0], wanted) - 1 if self._columns else -1
        return Entry(*(column[index] for column in self._columns)) if index >= 0 else None


class _Build:
    """Reads single tiles of the newest build at the source."""

    def __init__(self) -> None:
        self._url = newest_build(TIMEOUT)[1]
        start, self._etag = read_range(self._url, 0, FIRST_READ, timeout=TIMEOUT)
        self._header = Header.parse(start)
        root = self._header.root_offset
        self._root = _Directory(start[root : root + self._header.root_length])
        self._locks: dict[int, threading.Lock] = {}
        self._leaf = lru_cache(maxsize=16)(self._read_leaf)

    def _read(self, offset: int, length: int) -> bytes:
        return read_range(self._url, offset, length, self._etag, TIMEOUT)[0]

    def _read_leaf(self, offset: int, length: int) -> _Directory:
        return _Directory(self._read(self._header.leaves_offset + offset, length))

    def tile(self, z: int, x: int, y: int) -> bytes | None:
        """The tile, compressed with gzip, or None if there is none."""
        wanted = tile_id(z, x, y)
        directory = self._root
        for _ in range(4):
            entry = directory.find(wanted)
            if entry is None:
                return None
            if entry.run:
                if wanted >= entry.tile_id + entry.run:
                    return None
                return self._read(self._header.data_offset + entry.offset, entry.length)
            # Neighbors need the same directory at the same time, so only one thread downloads it
            with self._locks.setdefault(entry.offset, threading.Lock()):
                directory = self._leaf(entry.offset, entry.length)
        raise DownloadError("too many levels of directories")


class TileCache:
    """Can be used like Archive in pmtiles.py. Safe to use from several threads and processes."""

    on_demand = True

    def __init__(self, directory: Path, max_zoom: int, days: int) -> None:
        self.directory = directory
        self.max_zoom = max_zoom
        self.days = days
        self._pool = ThreadPoolExecutor(WORKERS, thread_name_prefix="tiles")
        self._lock = threading.Lock()
        self._build: _Build | None = None
        self._failed_at: float | None = None

    def _path(self, z: int, x: int, y: int) -> Path:
        return self.directory / str(z) / str(x) / f"{y}{SUFFIX}"

    # ----- Use -----

    def available(self, tiles: Sequence[Tile]) -> Iterator[Tile]:
        """Give the tiles in order, and download missing ones shortly before they are needed.

        Leaves out tiles that cannot be downloaded in time. Late ones are ready for the next map.
        """
        deadline = time.monotonic() + BUDGET
        for start in range(0, len(tiles), WORKERS):
            batch = tiles[start : start + WORKERS]
            missing = [tile for tile in batch if not self._use(*tile)]
            jobs = {}
            if time.monotonic() < deadline:
                jobs = {tile: self._pool.submit(self._download, *tile) for tile in missing}
                wait(jobs.values(), timeout=max(0, deadline - time.monotonic()))
            failed = set(missing)
            for tile, job in jobs.items():
                if not job.done():
                    continue
                if error := job.exception():
                    logger.warning("Cannot download a part of the map: %s", error)
                else:
                    failed.discard(tile)
            yield from (tile for tile in batch if tile not in failed)

    def _use(self, z: int, x: int, y: int) -> bool:
        """Keep the tile for another period. False if it is not here."""
        try:
            os.utime(self._path(z, x, y))
            return True
        except OSError:
            return False

    def tile(self, z: int, x: int, y: int) -> bytes | None:
        """The uncompressed tile, or None if there is none."""
        try:
            packed = self._path(z, x, y).read_bytes()
            if not packed:  # Can remain after a power failure, and gzip accepts it
                raise EOFError
            data = gzip.decompress(packed)
        except (OSError, EOFError, zlib.error):
            # Broken, or another process has just deleted it
            data = gzip.decompress(self._download(z, x, y))
        return data or None

    # ----- Download -----

    def _download(self, z: int, x: int, y: int) -> bytes:
        """Download one tile into the cache. All problems become an OSError."""
        try:
            build = self._source()
            try:
                data = build.tile(z, x, y)
            except SourceChanged:
                # The source deletes builds after about a week
                self._forget(build)
                data = self._source().tile(z, x, y)
            # An empty file stands for a tile that does not exist, so that it is not requested again
            data = data or gzip.compress(b"", mtime=0)
            gzip.decompress(data)
        except (DownloadError, http.client.HTTPException, ValueError, EOFError, zlib.error) as error:
            raise OSError(str(error)) from error
        path = self._path(z, x, y)
        path.parent.mkdir(parents=True, exist_ok=True)
        # Other processes must never see a half-written tile
        handle, part = tempfile.mkstemp(suffix=PART, dir=path.parent)
        try:
            with os.fdopen(handle, "wb") as file:
                file.write(data)
            os.replace(part, path)
        except OSError:
            Path(part).unlink(missing_ok=True)
            raise
        return data

    def _source(self) -> _Build:
        with self._lock:
            if self._build is None:
                if self._failed_at is not None and time.monotonic() - self._failed_at < RETRY_AFTER:
                    raise DownloadError("the source could not be reached a moment ago")
                try:
                    self._build = _Build()
                except Exception:
                    self._failed_at = time.monotonic()
                    raise
                self._failed_at = None
            return self._build

    def _forget(self, build: _Build) -> None:
        with self._lock:
            if self._build is build:
                self._build = None

    # ----- Garbage collection -----

    def collect_garbage(self) -> tuple[int, int]:
        """Delete tiles that were not used for the given days. Returns their number and size."""
        limit = time.time() - self.days * DAY
        count = size = 0
        for folder, _, names in os.walk(self.directory, topdown=False):
            for name in names:
                # Never touch files that are not from here
                if not name.endswith((SUFFIX, PART)):
                    continue
                path = Path(folder, name)
                try:
                    status = path.stat()
                    if status.st_mtime >= limit:
                        continue
                    path.unlink()
                except OSError as error:  # Another process was faster, or Windows has it open
                    logger.debug("Cannot delete %s: %s", path, error)
                    continue
                count += 1
                size += status.st_size
            if Path(folder) != self.directory:
                try:
                    os.rmdir(folder)
                except OSError:  # Not empty
                    pass
        if count:
            logger.info("Deleted %d unused map tiles (%.1f MB)", count, size / 10**6)
        return count, size

    def collect_garbage_daily(self) -> None:
        """Never returns. Run it in a thread."""
        while True:
            self.collect_garbage()
            time.sleep(DAY)
