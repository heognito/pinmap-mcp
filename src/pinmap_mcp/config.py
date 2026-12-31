"""The configuration file. Its keys are the command line options, which always win over the file."""

import os
import sys
import tomllib
from pathlib import Path

NAME = Path("pinmap-mcp") / "config.toml"
# "transport" is not here on purpose. One file may be shared by a service (HTTP) and by clients (stdio)
KEYS = {
    "host": str,
    "port": int,
    "japan_map": str,
    "osm_zoom": int,
    "osm_dir": str,
    "osm_download": str,
    "osm_cache_days": int,
    "osm_detail": str,
}


class ConfigError(Exception):
    pass


def candidates() -> list[Path]:
    """Where the file is looked for. Only the first one that exists is used."""
    if sys.platform == "win32":
        roots = [os.environ.get("APPDATA"), os.environ.get("PROGRAMDATA")]
    else:
        roots = [os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config"), "/etc"]
    return [Path(root) / NAME for root in roots if root]


def find() -> Path | None:
    return next((path for path in candidates() if path.is_file()), None)


def to_arguments(path: Path) -> list[str]:
    """Turn the file into command line arguments, so that argparse checks the values."""
    try:
        with path.open("rb") as file:
            values = tomllib.load(file)
    except (OSError, ValueError) as error:
        raise ConfigError(f"cannot read {path}: {error}") from error
    arguments = []
    for key, value in values.items():
        if key not in KEYS:
            raise ConfigError(f"{path}: unknown key {key!r}. Known keys: {', '.join(KEYS)}")
        if type(value) is not KEYS[key]:
            raise ConfigError(f"{path}: {key} must be {'a number' if KEYS[key] is int else 'a string'}")
        if key == "osm_dir":
            value = os.path.expanduser(value)
        arguments.append(f"--{key.replace('_', '-')}={value}")
    return arguments
