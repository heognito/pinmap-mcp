import pytest
from fake_osm import KEY, ZOOM, make_archive

from pinmap_mcp.store import Store


@pytest.fixture(scope="session")
def world():
    return make_archive()


@pytest.fixture
def store(tmp_path, world):
    """A directory with data up to zoom 5."""
    (tmp_path / f"osm-{KEY.removesuffix('.pmtiles')}-z{ZOOM}.pmtiles").write_bytes(world)
    return Store(tmp_path)
