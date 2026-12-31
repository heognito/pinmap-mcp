import base64
import gzip

import fake_osm
import pytest

from pinmap_mcp.geo import distance_km, group_nearby, in_japan, unwrap
from pinmap_mcp.tiles import DETAILS, Detail, _coarsen, cut_out, trim_tile

TOKYO, YOKOHAMA, OSAKA = (35.6812, 139.7671), (35.4437, 139.6380), (34.7025, 135.4959)
PARIS, VERSAILLES, LONDON = (48.8566, 2.3522), (48.8049, 2.1204), (51.5074, -0.1278)


def test_distance():
    assert distance_km(TOKYO, OSAKA) == pytest.approx(403, abs=5)
    assert distance_km((0, 179.9), (0, -179.9)) == pytest.approx(22, abs=1)


def test_groups():
    assert group_nearby([TOKYO]) == [[0]]
    assert group_nearby([TOKYO, OSAKA, YOKOHAMA]) == [[0, 2], [1]]
    assert group_nearby([PARIS, LONDON, VERSAILLES, TOKYO]) == [[0, 2], [1], [3]]
    # Neighbors are near each other, but the ends are too far apart
    assert group_nearby([(0, 0), (0, 1), (0, 2)]) == [[0, 1], [2]]


def test_unwrap():
    assert unwrap([(0, 179), (0, -179)]) == [(0, 179), (0, 181)]
    assert unwrap([PARIS, LONDON]) == [PARIS, LONDON]


@pytest.mark.parametrize(
    ("place", "expected"),
    [(TOKYO, True), ((26.2, 127.7), True), ((43.06, 141.35), True), ((34.2, 129.29), True), (PARIS, False),
     ((37.57, 126.98), False), ((35.1, 129.04), False), ((25.03, 121.56), False), ((43.12, 131.9), False)],
)  # fmt: skip
def test_in_japan(place, expected):
    assert in_japan(*place) is expected


def test_trim_keeps_only_what_the_view_uses():
    small = trim_tile(fake_osm.tile("Main Street"), 5)
    for text in (b"earth", b"roads", b"highway", b"Main Street", "道".encode()):
        assert text in small
    for text in (b"pois", b"cafe", b"name:fr", b"Rue", b"oneway"):
        assert text not in small


def test_coarsen():
    line = fake_osm.geometry((0, 0), (3, 2), (9, 1), (4096, 4090))
    assert _coarsen(line, 8) == fake_osm.geometry((0, 0), (8, 0), (4096, 4088))
    assert _coarsen(line, 1) == line
    assert _coarsen(fake_osm.SQUARE, 8) == fake_osm.SQUARE


def covers(osm, lat, lng):
    (south, west), (north, east) = osm["bounds"]
    return south < lat < north and west < lng < east


@pytest.mark.parametrize(
    "points", [[PARIS], [PARIS, VERSAILLES], [(-17.8, 179.9), (-17.0, -179.9)], [(84.9, 0)]]
)
def test_cut_out(store, points):
    osm = cut_out(store.archive(), unwrap(points), DETAILS["standard"])
    assert osm["dataZoom"] == fake_osm.ZOOM
    assert osm["firstZoom"] <= osm["maxZoom"] <= 18
    for lat, lng in unwrap(points):
        assert covers(osm, lat, lng)
    for key, value in osm["tiles"].items():
        z, x, y = map(int, key.split("/"))
        assert 0 <= x < 1 << z and 0 <= y < 1 << z
        assert b"earth" in gzip.decompress(base64.b64decode(value))


def test_details_in_japan_are_only_for_openstreetmap(store):
    # The deepest zoom is used only near pins that are drawn with OpenStreetMap
    detail = Detail(limit=10**6, step=1, coarse=2)
    wide = [TOKYO, (36.9, 140.9)]
    zooms = [
        {int(key.split("/")[0]) for key in cut_out(store.archive(), wide, detail, japan)["tiles"]}
        for japan in (False, True)
    ]
    assert zooms[0] <= zooms[1] and fake_osm.ZOOM in zooms[1]


def test_cut_out_respects_limit(store):
    everything = cut_out(store.archive(), [PARIS], Detail(limit=10**6, step=1, coarse=0))["tiles"]
    limit = sum(map(len, everything.values())) // 2
    part = cut_out(store.archive(), [PARIS], Detail(limit=limit, step=1, coarse=0))["tiles"]
    assert 0 < sum(map(len, part.values())) <= limit
    assert cut_out(store.archive(), [PARIS], Detail(limit=10, step=1, coarse=0)) is None
