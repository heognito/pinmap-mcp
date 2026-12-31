import os

import pytest

from pinmap_mcp import config
from pinmap_mcp import server as server_module
from pinmap_mcp.store import default_directory


@pytest.fixture
def start(monkeypatch, tmp_path):
    """Run main() with arguments and return what the server is started with."""
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "user"))
    monkeypatch.setattr(config, "candidates", lambda: [tmp_path / "user.toml", tmp_path / "etc.toml"])
    monkeypatch.setattr(
        server_module.threading, "Thread", lambda **_: type("T", (), {"start": lambda s: None})()
    )

    def run(*arguments):
        started = {}

        class Server:
            def run(self, transport, **options):
                started.update(options, transport=transport)

        def create(store, detail, japan):
            started.update(store=store, detail=detail, japan=japan)
            return Server()

        monkeypatch.setattr(server_module, "create_server", create)
        monkeypatch.setattr("sys.argv", ["pinmap-mcp", *arguments])
        server_module.main()
        return started

    return run


def test_first_file_is_used_and_options_win(start, tmp_path):
    (tmp_path / "etc.toml").write_text('host = "localhost"\nport = 9000\n')
    assert start("--transport", "streamable-http")["port"] == 9000
    (tmp_path / "user.toml").write_text(f'port = 9001\nosm_zoom = 3\nosm_dir = "{tmp_path / "osm"}"\n')
    started = start("--transport", "streamable-http")
    assert (started["host"], started["port"]) == ("127.0.0.1", 9001)
    assert started["store"].directory == tmp_path / "osm"
    assert start("--transport", "streamable-http", "--port", "9002")["port"] == 9002
    (tmp_path / "other.toml").write_text("osm_zoom = 0")
    assert start("--config", str(tmp_path / "other.toml"))["store"] is None


@pytest.mark.parametrize(
    ("text", "message"),
    [
        ("transport = 'stdio'", "unknown key 'transport'"),
        ("port = '80'", "port must be a number"),
        ("osm_zoom = true", "osm_zoom must be a number"),
        ("osm_zoom = 99", "--osm-zoom"),
        ("osm_cache_days = 0", "must be 1 or more"),
        ("osm_detail = 'best'", "--osm-detail"),
        ("japan_map = 'google'", "--japan-map"),
        ("japan_map = 'osm'\nosm_zoom = 0", "--japan-map osm needs --osm-zoom"),
        ("port = ", "cannot read"),
    ],
)
def test_mistakes_are_explained(start, tmp_path, capsys, text, message):
    (tmp_path / "user.toml").write_text(text)
    with pytest.raises(SystemExit) as stopped:
        start()
    assert stopped.value.code == 2
    assert message in capsys.readouterr().err


def test_map_of_japan(start, tmp_path):
    assert start()["japan"] is False
    (tmp_path / "user.toml").write_text('japan_map = "osm"')
    assert start()["japan"] is True
    assert start("--japan-map", "gsi")["japan"] is False


def test_on_demand(start, tmp_path):
    (tmp_path / "user.toml").write_text(f'osm_dir = "{tmp_path}"\nosm_download = "on-demand"')
    cache = start()["store"].archive()
    assert (cache.directory, cache.max_zoom, cache.days) == (tmp_path / "tiles", 15, 30)
    cache = start("--osm-zoom", "12", "--osm-cache-days", "7")["store"].archive()
    assert (cache.max_zoom, cache.days) == (12, 7)
    assert start("--osm-download", "never")["store"].archive() is None


def test_garbage_collection_command(start, tmp_path, capsys):
    tile = tmp_path / "tiles" / "1" / "0" / "0.mvt.gz"
    tile.parent.mkdir(parents=True)
    tile.write_bytes(b"x")
    os.utime(tile, (0, 0))
    assert start("--osm-gc", "--osm-dir", str(tmp_path)) == {}  # No server
    assert "Deleted 1 unused map tiles" in capsys.readouterr().out
    assert not tile.exists()


def test_missing_file(start, tmp_path, capsys):
    with pytest.raises(SystemExit):
        start("--config", str(tmp_path / "none.toml"))
    assert "cannot read" in capsys.readouterr().err


def test_example_file_is_valid(start):
    example = "packaging/config.toml"
    text = open(example).read()
    assert start("--config", example)["transport"] == "stdio"
    # Every key is shown, with its default
    assert all(f"\n#{key} = " in text or f"\n{key} = " in text for key in config.KEYS)


def test_service_uses_its_own_directory(monkeypatch, tmp_path):
    monkeypatch.setenv("STATE_DIRECTORY", str(tmp_path))
    assert default_directory() == tmp_path
