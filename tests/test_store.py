import json
import shutil
from collections import namedtuple

import fake_osm
import pytest

from pinmap_mcp import store as store_module
from pinmap_mcp.pmtiles import Archive, FormatError, tile_id
from pinmap_mcp.store import DownloadError, Store


@pytest.fixture
def source(world, monkeypatch):
    with fake_osm.serve(world) as server:
        monkeypatch.setattr(store_module, "BUILDS_URL", server.url + "builds.json")
        monkeypatch.setattr(store_module, "BUILD_URL", server.url)
        monkeypatch.setattr(store_module.time, "sleep", lambda _: None)
        yield server


def names(directory):
    return sorted(path.name for path in directory.iterdir())


def test_tile_ids():
    # Examples in the specification
    assert [tile_id(*zxy) for zxy in ((0, 0, 0), (1, 0, 0), (1, 0, 1), (1, 1, 1), (1, 1, 0), (2, 0, 0))] == [
        0, 1, 2, 3, 4, 5,
    ]  # fmt: skip
    assert tile_id(12, 3423, 1763) == 19078479


@pytest.mark.parametrize("zoom", [1, 3, fake_osm.ZOOM])
def test_download_only_wanted_zooms(tmp_path, world, source, zoom):
    store = Store(tmp_path / "new")
    assert store.archive() is None and store.progress() is None
    store.download(zoom)
    assert names(tmp_path / "new") == ["download.lock", f"osm-20260101-z{zoom}.pmtiles"]

    archive = store.archive()
    (tmp_path / "source").write_bytes(world)
    original = Archive(tmp_path / "source")
    assert archive.max_zoom == zoom
    for z in range(zoom + 1):
        for x in range(1 << z):
            for y in range(1 << z):
                assert archive.tile(z, x, y) == original.tile(z, x, y) != None  # noqa: E711
    assert archive.tile(zoom + 1, 0, 0) is None

    # No requests when the data is there already
    source.ranges.clear()
    store.download(zoom)
    store.download(1)
    assert source.ranges == []


def test_download_continues_after_disconnection(tmp_path, source):
    store = Store(tmp_path)
    source.cut = 20_000  # larger than the directories, smaller than the data
    store.download(fake_osm.ZOOM)
    starts = [first for first, _ in source.ranges]
    assert starts.count(16384) == 1 and 16384 + 20_000 in starts
    assert store.archive().max_zoom == fake_osm.ZOOM


def test_download_continues_in_next_process(tmp_path, source, monkeypatch):
    monkeypatch.setattr(store_module, "MAX_FAILURES", 1)
    source.cut = 20_000
    with pytest.raises(DownloadError, match="too many times"):
        Store(tmp_path).download(fake_osm.ZOOM)
    assert 0 < Store(tmp_path).progress() < 100
    assert Store(tmp_path).archive() is None

    source.ranges.clear()
    Store(tmp_path).download(fake_osm.ZOOM)
    assert [first for first, _ in source.ranges] == [16384 + 20_000]
    assert Store(tmp_path).progress() is None


def test_download_starts_over_when_build_is_gone(tmp_path, source, monkeypatch):
    monkeypatch.setattr(store_module, "MAX_FAILURES", 1)
    source.cut = 20_000
    with pytest.raises(DownloadError):
        Store(tmp_path).download(fake_osm.ZOOM)
    monkeypatch.setattr(store_module, "MAX_FAILURES", 8)
    source.key = "20260109.pmtiles"
    Store(tmp_path).download(fake_osm.ZOOM)
    assert names(tmp_path) == ["download.lock", "osm-20260109-z5.pmtiles"]


def test_deeper_data_replaces_old_one(tmp_path, source):
    store = Store(tmp_path)
    store.download(2)
    assert store.archive().max_zoom == 2
    store.download(4)
    assert store.archive().max_zoom == 4
    assert names(tmp_path) == ["download.lock", "osm-20260101-z4.pmtiles"]


def test_disk_space_is_checked_first(tmp_path, source, monkeypatch):
    usage = namedtuple("usage", "total used free")
    monkeypatch.setattr(shutil, "disk_usage", lambda _: usage(1, 1, 1000))
    with pytest.raises(DownloadError, match="Not enough disk space"):
        Store(tmp_path).download(3)
    assert names(tmp_path) == ["download.lock"]


def test_only_one_process_downloads(tmp_path, source):
    store = Store(tmp_path)
    with store._lock() as locked:
        assert locked
        Store(tmp_path).download(3)
    assert source.ranges == [] and store.archive() is None


def test_too_deep_zoom(tmp_path, source):
    with pytest.raises(DownloadError, match="up to 5"):
        Store(tmp_path).download(6)


def test_broken_files_are_ignored(tmp_path, store):
    (tmp_path / "osm-20270101-z9.pmtiles").write_bytes(b"broken")
    (tmp_path / "download.json").write_text(json.dumps({}))
    assert store.archive().max_zoom == fake_osm.ZOOM
    assert store.progress() is None
    with pytest.raises(FormatError):
        Archive(tmp_path / "osm-20270101-z9.pmtiles")


@pytest.mark.parametrize("state", ["{}", "[]", '{"zoom": 3}', "not JSON"])
def test_broken_record_of_a_download(tmp_path, source, state):
    (tmp_path / "download.json").write_text(state)
    (tmp_path / "download.part").write_bytes(b"old")
    store = Store(tmp_path)
    assert store.progress() is None
    store.download(3)
    assert names(tmp_path) == ["download.lock", "osm-20260101-z3.pmtiles"]


def test_another_page_instead_of_the_builds_is_tried_again(tmp_path, source, monkeypatch):
    """As on a public network before the login."""
    answers = []

    def load(response):
        answers.append(response.read())
        return json.loads("<html>" if len(answers) < 3 else answers[-1])

    monkeypatch.setattr(store_module.json, "load", load)
    Store(tmp_path).download(3)
    assert len(answers) == 3 and Store(tmp_path).archive().max_zoom == 3
