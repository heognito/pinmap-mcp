"""Where the OpenStreetMap data is kept, and how it is downloaded.

The source is the daily build of Protomaps (whole world, up to zoom 15, about 140 GB). Its tiles are sorted
from low to high zoom, so one request from the start gets everything up to the wanted zoom.
The result is saved as a smaller PMTiles file.

Files in the directory:
  osm-<date of the build>-z<zoom>.pmtiles  data that is ready to use
  download.part, download.json             unfinished download, continued on the next start
  download.lock                            keeps two processes from downloading at the same time
  tiles/                                   single tiles, only with --osm-download on-demand (cache.py)
"""

import http.client
import json
import logging
import os
import re
import shutil
import sys
import time
import urllib.error
import urllib.request
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import replace
from pathlib import Path
from typing import TYPE_CHECKING

from pinmap_mcp.pmtiles import (
    FIRST_READ,
    READ_ERRORS,
    Archive,
    Entry,
    FormatError,
    Header,
    first_tile_id,
    pack_directory,
    parse_directory,
)

if TYPE_CHECKING:
    from pinmap_mcp.cache import TileCache

logger = logging.getLogger(__name__)

BUILDS_URL = "https://build-metadata.protomaps.dev/builds.json"
BUILD_URL = "https://build.protomaps.com/"
# Version of the map schema. The view cannot draw another major version
SCHEMA = "4."
MAX_ZOOM = 15
# The source rejects the default name of Python
USER_AGENT = "pmtiles-downloader/1.0"
TIMEOUT = 60
CHUNK = 1 << 20
# Free space to leave after the download
SPARE = 2 * 10**9
# Give up after this many failures in a row without any progress
MAX_FAILURES = 8
# What download.json contains
STATE_KEYS = {"zoom", "key", "etag", "source_offset", "header_size", "data_length"}


class DownloadError(Exception):
    pass


class SourceChanged(DownloadError):
    """The file at the source is gone or changed, so the download cannot continue."""


def default_directory() -> Path:
    """The usual place for data of one user on each OS."""
    if state := os.environ.get("STATE_DIRECTORY"):  # set by StateDirectory= of systemd
        return Path(state)
    if sys.platform == "win32":
        base = Path(os.environ.get("LOCALAPPDATA") or Path.home() / "AppData" / "Local")
    elif sys.platform == "darwin":
        base = Path.home() / "Library" / "Application Support"
    else:
        base = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local" / "share")
    return base / "pinmap-mcp"


class Store:
    def __init__(self, directory: Path, cache: "TileCache | None" = None) -> None:
        """With a cache, tiles come only from there, and nothing here is downloaded."""
        self.directory = directory
        self._cache = cache
        self._archive: Archive | None = None

    @property
    def _part(self) -> Path:
        return self.directory / "download.part"

    @property
    def _state(self) -> Path:
        return self.directory / "download.json"

    # ----- Use -----

    def _installed(self) -> list[tuple[int, str, Path]]:
        """Usable files, best first: deeper zoom, then newer."""
        found = []
        if self.directory.is_dir():
            for path in self.directory.iterdir():
                if match := re.fullmatch(r"osm-(\d{8})-z(\d+)\.pmtiles", path.name):
                    found.append((int(match[2]), match[1], path))
        return sorted(found, reverse=True)

    def archive(self) -> "Archive | TileCache | None":
        """The data to use now. Also finds data that another process has finished downloading."""
        if self._cache:
            return self._cache
        for _, _, path in self._installed():
            if self._archive is None or self._archive.path != path:
                try:
                    self._archive = Archive(path)
                except READ_ERRORS as error:
                    logger.warning("Cannot read %s: %s", path, error)
                    continue
            return self._archive
        return None

    def progress(self) -> int | None:
        """Progress of the download in percent, or None if there is no unfinished download."""
        try:
            state = json.loads(self._state.read_text(encoding="utf-8"))
            done = self._part.stat().st_size - state["header_size"]
            return max(0, min(99, done * 100 // state["data_length"]))
        except (OSError, ValueError, KeyError, TypeError):
            return None

    # ----- Download -----

    def download(self, zoom: int) -> None:
        """Download the data up to the zoom unless it is there already. Returns when it is done."""
        if self._has(zoom):
            return
        self.directory.mkdir(parents=True, exist_ok=True)
        with self._lock() as locked:
            if not locked:
                logger.info("Another process is downloading the OpenStreetMap data")
                return
            # Another process may have finished it just before the lock
            if self._has(zoom):
                return
            failures = 0
            while True:
                before = self._part_size()
                try:
                    self._continue(zoom)
                    return
                except SourceChanged as error:
                    logger.info("Starting over: %s", error)
                    self._discard()
                    failures += 1
                except (*READ_ERRORS, http.client.HTTPException) as error:
                    failures = 1 if self._part_size() > before else failures + 1
                    logger.warning("Download interrupted: %s", error)
                if failures >= MAX_FAILURES:
                    raise DownloadError("The download failed too many times. Restart to continue it.")
                time.sleep(min(300, 5 * 2**failures))

    def _has(self, zoom: int) -> bool:
        return any(installed >= zoom for installed, _, _ in self._installed())

    def _part_size(self) -> int:
        try:
            return self._part.stat().st_size
        except OSError:
            return 0

    def _discard(self) -> None:
        self._state.unlink(missing_ok=True)
        self._part.unlink(missing_ok=True)

    @contextmanager
    def _lock(self) -> Iterator[bool]:
        """The OS releases it when the process ends."""
        with (self.directory / "download.lock").open("a+b") as file:
            try:
                if sys.platform == "win32":
                    import msvcrt

                    file.seek(0)
                    msvcrt.locking(file.fileno(), msvcrt.LK_NBLCK, 1)
                else:
                    import fcntl

                    fcntl.flock(file, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except OSError:
                yield False
                return
            yield True

    def _continue(self, zoom: int) -> None:
        try:
            state = json.loads(self._state.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            state = None
        # Also start over if the file is broken or from another version
        usable = isinstance(state, dict) and STATE_KEYS <= state.keys() and state["zoom"] == zoom
        if not usable or self._part_size() < state["header_size"]:
            self._discard()
            state = self._start(zoom)
        self._fetch_data(state)
        self._finish(state)

    def _start(self, zoom: int) -> dict:
        """Choose the newest build and write new directories at the start of download.part."""
        key, url = newest_build()
        start, etag = read_range(url, 0, FIRST_READ)
        header = Header.parse(start)
        if header.max_zoom < zoom:
            raise DownloadError(f"The data has zoom levels up to {header.max_zoom}, not {zoom}.")
        limit = first_tile_id(zoom + 1)
        root = parse_directory(start[header.root_offset : header.root_offset + header.root_length])
        root = [entry for entry in root if entry.tile_id < limit]
        if any(entry.run for entry in root):
            raise FormatError("tiles in the root directory are not supported")

        # The needed directories are at the start, without gaps
        logger.info("Reading the index of %s", key)
        leaves, _ = read_range(url, header.leaves_offset, root[-1].offset + root[-1].length, etag)
        length = 0
        last = b""
        for entry in root:
            entries = parse_directory(leaves[entry.offset : entry.offset + entry.length])
            if any(not item.run for item in entries):
                raise FormatError("nested directories are not supported")
            if entry is root[-1]:
                entries = [
                    item._replace(run=min(item.run, limit - item.tile_id))
                    for item in entries
                    if item.tile_id < limit
                ]
                last = pack_directory(entries)
            # Equal tiles point to earlier data, so the last row is not always the end
            length = max(length, *(item.offset + item.length for item in entries))
        # Only the last directory changes: rows of higher zooms are removed
        leaves = leaves[: root[-1].offset] + last
        root[-1] = Entry(root[-1].tile_id, root[-1].offset, len(last), 0)

        metadata, _ = read_range(url, header.metadata_offset, header.metadata_length, etag)
        packed = pack_directory(root)
        offsets = [header.root_offset, header.root_offset + len(packed)]
        offsets += [offsets[-1] + len(metadata)]
        offsets += [offsets[-1] + len(leaves)]
        if offsets[1] > FIRST_READ:
            raise FormatError("the root directory is too large")
        new = replace(
            header.with_max_zoom(zoom),
            root_length=len(packed),
            metadata_offset=offsets[1],
            leaves_offset=offsets[2],
            leaves_length=len(leaves),
            data_offset=offsets[3],
            data_length=length,
        )

        free = shutil.disk_usage(self.directory).free
        if free < offsets[3] + length + SPARE:
            raise DownloadError(
                f"Not enough disk space in {self.directory}: {_gb(offsets[3] + length + SPARE)} is needed, "
                f"but only {_gb(free)} is free."
            )
        self._part.write_bytes(new.pack() + packed + metadata + leaves)
        state = {
            "zoom": zoom,
            "key": key,
            "etag": etag,
            "source_offset": header.data_offset,
            "header_size": offsets[3],
            "data_length": length,
        }
        self._state.write_text(json.dumps(state), encoding="utf-8")
        logger.info("Downloading the OpenStreetMap data %s up to zoom %d (%s)", key, zoom, _gb(length))
        return state

    def _fetch_data(self, state: dict) -> None:
        total = state["data_length"]
        done = self._part_size() - state["header_size"]
        if done >= total:
            return
        shown = done * 10 // total
        start = state["source_offset"] + done
        with (
            _open(BUILD_URL + state["key"], start, total - done, state["etag"]) as response,
            self._part.open("ab") as file,
        ):
            while done < total:
                chunk = response.read(min(CHUNK, total - done))
                if not chunk:
                    raise OSError("the connection was closed")
                file.write(chunk)
                done += len(chunk)
                if done * 10 // total > shown:
                    shown = done * 10 // total
                    logger.info("OpenStreetMap data: %d%% of %s", shown * 10, _gb(total))
            file.flush()
            os.fsync(file.fileno())

    def _finish(self, state: dict) -> None:
        if self._part_size() != state["header_size"] + state["data_length"]:
            raise SourceChanged("the size of the downloaded file is wrong")
        try:
            # Read one tile of the first and the last zoom to check the new directories
            archive = Archive(self._part)
            side = 1 << state["zoom"]
            if archive.tile(0, 0, 0) is None or archive.tile(state["zoom"], side // 2, side // 3) is None:
                raise FormatError("a tile is missing")
        except READ_ERRORS as error:
            raise SourceChanged(f"the downloaded file is broken: {error}") from error
        old = self._installed()
        name = f"osm-{state['key'].removesuffix('.pmtiles')}-z{state['zoom']}.pmtiles"
        self._part.replace(self.directory / name)
        self._state.unlink(missing_ok=True)
        for _, _, path in old:
            if path.name != name:
                try:
                    path.unlink()
                except OSError as error:  # Windows cannot delete files in use
                    logger.warning("Cannot delete the old data %s: %s", path, error)
        logger.info("The OpenStreetMap data is ready: %s", self.directory / name)


def _gb(size: int) -> str:
    return f"{size / 10**9:.1f} GB"


def newest_build(timeout: float = TIMEOUT) -> tuple[str, str]:
    """Name and URL of the newest build that the view can draw."""
    with _open(BUILDS_URL, timeout=timeout) as response:
        try:
            builds = json.load(response)
        except ValueError as error:  # For example the login page of a public network
            raise OSError("the list of builds cannot be read") from error
    keys = [
        build["key"]
        for build in builds
        if str(build.get("version", "")).startswith(SCHEMA)
        and re.fullmatch(r"\d{8}\.pmtiles", build.get("key", ""))
    ]
    if not keys:
        raise DownloadError("No usable build of the OpenStreetMap data was found.")
    return max(keys), BUILD_URL + max(keys)


def _open(
    url: str,
    start: int = 0,
    length: int | None = None,
    etag: str | None = None,
    timeout: float = TIMEOUT,
):
    headers = {"User-Agent": USER_AGENT}
    if length is not None:
        headers["Range"] = f"bytes={start}-{start + length - 1}"
    if etag:
        headers["If-Match"] = etag
    try:
        response = urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=timeout)
    except urllib.error.HTTPError as error:
        # The source deletes builds after about a week
        if error.code in (404, 412, 416):
            raise SourceChanged(f"{url} is gone or changed ({error.code})") from error
        raise
    if length is not None:
        if response.status != 206:
            response.close()
            raise DownloadError(f"{url} does not support partial downloads")
        if etag and response.headers.get("ETag") != etag:
            response.close()
            raise SourceChanged(f"{url} changed")
    return response


def read_range(
    url: str, start: int, length: int, etag: str | None = None, timeout: float = TIMEOUT
) -> tuple[bytes, str]:
    with _open(url, start, length, etag, timeout) as response:
        data = response.read()
        if len(data) != length:
            raise OSError("the connection was closed")
        return data, response.headers.get("ETag") or ""
