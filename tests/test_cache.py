import gzip
import os
import time

import fake_osm
import pytest

from pinmap_mcp import cache as cache_module
from pinmap_mcp import store as store_module
from pinmap_mcp.cache import DAY, TileCache
from pinmap_mcp.pmtiles import Archive
from pinmap_mcp.server import osm_map
from pinmap_mcp.store import Store
from pinmap_mcp.tiles import DETAILS, Detail, cut_out

PARIS = (48.8566, 2.3522)
EVERYTHING = Detail(limit=10**7, step=2, coarse=2)


@pytest.fixture
def source(world, monkeypatch):
    with fake_osm.serve(world) as server:
        monkeypatch.setattr(store_module, "BUILDS_URL", server.url + "builds.json")
        monkeypatch.setattr(store_module, "BUILD_URL", server.url)
        yield server


@pytest.fixture
def cache(tmp_path):
    return TileCache(tmp_path / "tiles", fake_osm.ZOOM, 30)


def files(cache):
    return sorted(path for path in cache.directory.rglob("*") if path.is_file())


def age(path, days):
    then = time.time() - days * DAY
    os.utime(path, (then, then))


def fetch(cache, *tile):
    assert list(cache.available([tile])) == [tile]
    return cache.tile(*tile)


def test_tiles_are_equal_to_the_source(tmp_path, world, source, cache):
    (tmp_path / "source").write_bytes(world)
    original = Archive(tmp_path / "source")
    tiles = [(z, x, y) for z in range(4) for x in range(1 << z) for y in range(1 << z)]
    assert list(cache.available(tiles)) == tiles
    assert all(cache.tile(*tile) == original.tile(*tile) for tile in tiles)


def test_only_the_shown_area_is_downloaded_once(world, source, cache):
    osm = cut_out(cache, [PARIS], EVERYTHING)
    assert 0 < len(files(cache)) < 60
    # Every zoom from the zoomed-out map to the deepest one
    zooms = {int(key.split("/")[0]) for key in osm["tiles"]}
    assert zooms == set(range(min(zooms), fake_osm.ZOOM + 1))

    # The next process needs no network for the same map
    source.ranges.clear()
    source.key = "gone"
    again = TileCache(cache.directory, fake_osm.ZOOM, 30)
    assert cut_out(again, [PARIS], EVERYTHING) == osm
    assert source.ranges == []


def test_missing_tiles_are_remembered(source, cache):
    # The fake world ends at zoom 5
    assert fetch(cache, 6, 0, 0) is None
    source.ranges.clear()
    assert fetch(cache, 6, 0, 0) is None
    assert source.ranges == []


def test_garbage_collection(source, cache):
    fetch(cache, 0, 0, 0)
    fetch(cache, 1, 0, 0)
    old, recent = files(cache)
    age(old, 31)
    age(recent, 29)
    other = cache.directory / "notes.txt"
    other.write_text("not a tile")
    age(other, 99)
    size = old.stat().st_size
    assert cache.collect_garbage() == (1, size)
    assert files(cache) == [recent, other]
    assert not old.parent.exists()
    assert cache.collect_garbage() == (0, 0)


def test_every_use_extends_the_period(source, cache):
    # The second map comes from memory (_packed), and must still count as a use
    for _ in range(2):
        cut_out(cache, [PARIS], EVERYTHING)
        assert cache.collect_garbage() == (0, 0)
        for path in files(cache):
            age(path, 29)
    cut_out(cache, [PARIS], EVERYTHING)
    assert all(time.time() - path.stat().st_mtime < DAY for path in files(cache))


def test_garbage_collection_without_a_cache(cache):
    assert cache.collect_garbage() == (0, 0)


def test_broken_tile_is_downloaded_again(source, cache):
    good = fetch(cache, 1, 0, 0)
    (path,) = files(cache)
    for broken in (b"", b"broken", path.read_bytes()[:20]):
        path.write_bytes(broken)
        assert cache.tile(1, 0, 0) == good
        assert gzip.decompress(path.read_bytes()) == good


def test_build_that_is_gone_is_replaced(source, cache):
    fetch(cache, 0, 0, 0)
    source.key = "20260109.pmtiles"
    assert fetch(cache, 1, 0, 0)


def test_offline(source, cache, monkeypatch):
    fetch(cache, 0, 0, 0)
    offline = TileCache(cache.directory, fake_osm.ZOOM, 30)
    calls = []

    def fail(timeout):
        calls.append(timeout)
        raise OSError("no network")

    monkeypatch.setattr(cache_module, "newest_build", fail)
    # What is there can be used, and the source is not asked again and again
    assert list(offline.available([(0, 0, 0), *((3, x, 0) for x in range(8))])) == [(0, 0, 0)]
    assert len(calls) == 1
    # Without any tile, the view shows the rough map
    empty = TileCache(cache.directory / "none", fake_osm.ZOOM, 30)
    places = [{"lat": PARIS[0], "lng": PARIS[1]}]
    assert osm_map(Store(cache.directory, empty), DETAILS["standard"], places, False) is None


def test_slow_source_does_not_block_the_map(source, cache, monkeypatch):
    fetch(cache, 0, 0, 0)
    monkeypatch.setattr(cache_module, "BUDGET", 0)
    assert list(cache.available([(0, 0, 0), (1, 0, 0)])) == [(0, 0, 0)]


def test_downloads_stop_when_the_map_is_full(source, cache):
    # Nothing fits
    assert cut_out(cache, [PARIS], Detail(limit=10, step=2, coarse=2)) is None
    assert len(files(cache)) <= 2 * cache_module.WORKERS
