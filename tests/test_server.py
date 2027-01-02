import os
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request
import zlib
from importlib.metadata import version

import anyio
import pytest
from mcp import Client

from pinmap_mcp import server as server_module
from pinmap_mcp.server import (
    LINK_ORIGINS,
    MAX_PLACES,
    OSM_META,
    RESOURCE_URI,
    TILE_ORIGIN,
    create_server,
    load_html,
    main,
)

TOKYO = {"name": "東京駅", "lat": 35.681236, "lng": 139.767125}
SENSOJI = {"name": "浅草寺", "lat": 35.714835, "lng": 139.79671, "note": "雷門"}
PARIS = {"name": "Paris", "lat": 48.8566, "lng": 2.3522}
VERSAILLES = {"name": "Versailles", "lat": 48.8049, "lng": 2.1204}


def run(function, **options):
    async def main():
        async with Client(create_server(**options)) as client:
            return await function(client)

    return anyio.run(main)


def show(store=None, japan=False, **arguments):
    return run(lambda client: client.call_tool("show_map", arguments), store=store, japan=japan)


def check(*places):
    return run(lambda client: client.call_tool("check_map_fit", {"places": list(places)}))


def test_tool_points_to_the_view():
    tools = run(lambda client: client.list_tools()).tools
    assert sorted(tool.name for tool in tools) == ["check_map_fit", "show_map"]
    # The tool that only checks has no view
    assert {tool.name: (tool.meta or {}).get("ui") for tool in tools} == {
        "show_map": {"resourceUri": RESOURCE_URI},
        "check_map_fit": None,
    }


def test_text_for_the_model_is_english():
    async def texts(client):
        tools = (await client.list_tools()).tools
        return [client.instructions, *(f"{t.title} {t.description} {t.input_schema}" for t in tools)]

    for text in run(texts):
        assert text and text.isascii()


def test_version_option(monkeypatch, capsys):
    monkeypatch.setattr("sys.argv", ["pinmap-mcp", "--version"])
    with pytest.raises(SystemExit) as stopped:
        main()
    assert stopped.value.code == 0
    assert capsys.readouterr().out == f"pinmap-mcp {version('pinmap-mcp')}\n"


def test_view_may_load_only_gsi_tiles():
    content = run(lambda client: client.read_resource(RESOURCE_URI)).contents[0]
    assert content.mime_type == "text/html;profile=mcp-app"
    assert content.meta["ui"]["csp"] == {"resourceDomains": [TILE_ORIGIN], "frameDomains": LINK_ORIGINS}
    assert f'const TILE_ORIGIN = "{TILE_ORIGIN}"' in content.text


def test_html_is_self_contained():
    html = load_html()
    assert "__LEAFLET" not in html
    assert "<script src" not in html and "<link" not in html


def test_places_are_passed_to_the_view():
    result = show(places=[TOKYO, SENSOJI], connect=True)
    assert not result.is_error
    assert result.structured_content == {"places": [{**TOKYO, "note": ""}, SENSOJI], "connect": True}
    assert "1. 東京駅, 2. 浅草寺" in result.content[0].text


@pytest.mark.parametrize(
    ("places", "message"),
    [
        ([], "1 to 50"),
        ([TOKYO] * (MAX_PLACES + 1), "1 to 50"),
        ([{**TOKYO, "name": " "}], "name is empty"),
        ([TOKYO, {"name": "x", "lat": 139.7, "lng": 35.6}], "places[1]: lat must be between -90 and 90"),
        ([{"name": "x", "lat": 139.7, "lng": 35.6}], "swapped lat and lng"),
        ([{"name": "x", "lat": 35, "lng": 200}], "lng must be between"),
        ([{"name": "x", "lat": 0, "lng": 0}], "both 0"),
    ],
)
def test_mistakes_are_explained(places, message):
    result = show(places=places)
    assert result.is_error
    assert message in result.content[0].text


def test_far_places_are_split():
    result = show(places=[TOKYO, PARIS, SENSOJI, VERSAILLES])
    assert result.is_error
    text = result.content[0].text
    assert "Call show_map 2 times" in text
    assert "Map 1: 東京駅, 浅草寺. Map 2: Paris, Versailles." in text
    assert result.structured_content == {"split": True}


def test_check_map_fit():
    result = check(TOKYO, SENSOJI)
    assert result.content[0].text.startswith("Yes")
    assert result.structured_content == {"fits": True, "maps": [["東京駅", "浅草寺"]]}

    result = check(TOKYO, PARIS)
    assert not result.is_error
    assert result.content[0].text.startswith("No") and "Map 2: Paris." in result.content[0].text
    assert result.structured_content == {"fits": False, "maps": [["東京駅"], ["Paris"]]}

    assert "swapped" in check({"name": "x", "lat": 139.7, "lng": 35.6}).content[0].text


def test_overseas_map_is_put_in_meta(store, tmp_path):
    result = show(store, places=[PARIS])
    assert set(result.meta[OSM_META]) == {"tiles", "dataZoom", "firstZoom", "maxZoom", "bounds", "japan"}
    # Not in what the model reads
    assert "tiles" not in str(result.content) + str(result.structured_content)
    assert OSM_META not in (show(store, places=[TOKYO]).meta or {})


def test_openstreetmap_in_japan(store):
    osm = show(store, japan=True, places=[TOKYO]).meta[OSM_META]
    assert osm["japan"] is True and osm["tiles"]
    assert show(store, places=[PARIS]).meta[OSM_META]["japan"] is False


def test_without_overseas_data(tmp_path):
    empty = type("Empty", (), {"archive": lambda self: None, "progress": lambda self: 42})()
    assert show(empty, places=[PARIS]).meta[OSM_META] == {"progress": 42}
    assert OSM_META not in (show(places=[PARIS]).meta or {})


def test_broken_overseas_data_does_not_stop_the_map(store):
    path = store.archive().path
    path.write_bytes(path.read_bytes()[:20_000])
    result = show(store, places=[PARIS])
    assert not result.is_error and OSM_META not in (result.meta or {})


@pytest.mark.parametrize(
    "error", [zlib.error("x"), EOFError(), OSError("x"), IndexError("x"), ValueError("x")]
)
def test_broken_tiles_do_not_stop_the_map(store, monkeypatch, error):
    def broken(*_):
        raise error

    monkeypatch.setattr(store.archive(), "tile", broken)
    result = show(store, places=[PARIS])
    assert not result.is_error and OSM_META not in (result.meta or {})


@pytest.mark.parametrize(("works", "code"), [(True, 0), (False, 1)])
def test_download_only(monkeypatch, tmp_path, works, code):
    calls = []
    monkeypatch.setattr(server_module, "download", lambda store, zoom: calls.append((store, zoom)) or works)
    arguments = ["--osm-download", "only", "--osm-zoom", "3", "--osm-dir", str(tmp_path)]
    monkeypatch.setattr("sys.argv", ["pinmap-mcp", *arguments])
    with pytest.raises(SystemExit) as stopped:
        main()
    assert stopped.value.code == code
    assert [(store.directory, zoom) for store, zoom in calls] == [(tmp_path, 3)]


@pytest.mark.parametrize(
    ("arguments", "downloads", "has_store"),
    [
        (["--osm-zoom", "3"], True, True),
        (["--osm-zoom", "3", "--osm-download", "never"], False, True),
        (["--osm-zoom", "0"], False, False),
    ],
)
def test_download_starts_with_the_server(monkeypatch, tmp_path, arguments, downloads, has_store):
    calls = []

    class Server:
        def run(self, transport):
            calls.append(transport)

    class Thread:
        def __init__(self, target, args, daemon):
            assert daemon
            self.zoom = args[1]

        def start(self):
            calls.append(self.zoom)

    def fake_create(store, detail, japan):
        assert (store is not None) == has_store
        return Server()

    monkeypatch.setattr(server_module, "create_server", fake_create)
    monkeypatch.setattr(server_module.threading, "Thread", Thread)
    monkeypatch.setattr("sys.argv", ["pinmap-mcp", "--osm-dir", str(tmp_path), *arguments])
    main()
    assert calls == ([3] if downloads else []) + ["stdio"]


# Does what systemd does: puts the socket on file descriptor 3 and starts the server
ACTIVATE = """
import os, sys
os.dup2(int(sys.argv[1]), 3)
os.environ.update(LISTEN_FDS="1", LISTEN_PID=str(os.getpid()))
from pinmap_mcp.server import main
sys.argv = ["pinmap-mcp", "--transport", "streamable-http", "--osm-zoom", "0", "--port", "1"]
main()
"""


@pytest.mark.skipif(sys.platform == "win32", reason="systemd is only on Linux")
def test_socket_activation():
    def status(host):
        request = urllib.request.Request(
            f"http://127.0.0.1:{port}/mcp", b"{}", {"Host": host, "Content-Type": "application/json"}
        )
        try:
            return urllib.request.urlopen(request, timeout=20).status
        except urllib.error.HTTPError as error:
            return error.code

    with socket.create_server(("127.0.0.1", 0)) as listener:
        port = listener.getsockname()[1]
        number = listener.fileno()
        process = subprocess.Popen(
            [sys.executable, "-c", ACTIVATE, str(number)], pass_fds=[number], env=os.environ
        )
        try:
            # The connection waits in the socket until the server is ready
            started = time.monotonic()
            assert status("evil.example") == 421
            assert time.monotonic() - started < 20
            assert status(f"127.0.0.1:{port}") not in (404, 421)
        finally:
            process.terminate()
            process.wait(10)
