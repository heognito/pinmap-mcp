# Usage

[日本語](ja/usage.md)

- [Requirements](#requirements)
- [Install](#install)
- [Settings](#settings)
- [Map of Japan](#map-of-japan)
- [Data for places outside Japan](#data-for-places-outside-japan)
- [Run as a service](#run-as-a-service)
- [Client setup](#client-setup)
- [Tools](#tools)
- [What to tell the model](#what-to-tell-the-model)

## Requirements

- Python 3.13 or later with [uv](https://docs.astral.sh/uv/), or [Nix](https://nixos.org/)
- A client that supports [MCP Apps](https://modelcontextprotocol.io/extensions/apps/overview) (the extension is called `io.modelcontextprotocol/ui`). Other clients show a list of places as text instead of a map
- For maps of Japan, the device that shows the map must reach `https://cyberjapandata.gsi.go.jp`
- For maps of other countries, disk space on the server: 0.6 GB by default, or much less with [on-demand downloads](#download-only-what-is-shown)

## Install

| Method | Command |
|---|---|
| Try it without installing | `uvx pinmap-mcp` |
| Install the command | `uv tool install pinmap-mcp` |
| Run it from a clone | `uv run pinmap-mcp` |
| Nix | `nix run git+https://github.com/heognito/pinmap-mcp` |
| Debian, Ubuntu | Download the `.deb` from the [releases](../../../releases/latest), then `sudo apt install ./<file>.deb` |
| npm (Linux) | `npx --allow-remote=root -y <URL of the npm package in the releases>`. npm 12 refuses URLs without this option |
| Arch Linux | `cd packaging/arch && makepkg -si` in a clone |

The `.deb` and npm packages contain Python. They are for amd64, arm64 and 32-bit ARM (ARMv7), and need glibc 2.34 or later (2.36 on 32-bit ARM), such as Debian 12 or Ubuntu 24.04. They do not work on Alpine Linux.

`uvx` keeps the version that it downloaded first. To update, run `uvx pinmap-mcp@latest` once. To pin a version, use `pinmap-mcp@<version>` (with Nix, add `?rev=<commit>` to the URL). For code that is not released yet, use `uvx --from git+https://github.com/heognito/pinmap-mcp pinmap-mcp`.

## Settings

| Option | In the file | Default | Description |
|---|---|---|---|
| `--transport` | | `stdio` | `stdio`: the client starts the server. `streamable-http`: the server listens for HTTP |
| `--host` | `host` | `127.0.0.1` | Address to listen on, for `streamable-http` |
| `--port` | `port` | `8000` | Port to listen on, for `streamable-http` |
| `--japan-map` | `japan_map` | `gsi` | [Map of Japan](#map-of-japan): `gsi` or `osm` |
| `--osm-zoom` | `osm_zoom` | `8` | Deepest zoom level of the map data, 0 to 15. `0` turns it off. With `on-demand`, the default is `15` |
| `--osm-dir` | `osm_dir` | [see below](#where-the-data-is-kept) | Where the map data is kept |
| `--osm-download` | `osm_download` | `auto` | `auto`: download the whole world in the background when the server starts. `on-demand`: [download only what is shown](#download-only-what-is-shown). `never`: use only existing data. `only`: download and exit |
| `--osm-cache-days` | `osm_cache_days` | `30` | With `on-demand`, delete map tiles that were not used for this many days |
| `--osm-gc` | | | Delete the unused map tiles now and exit |
| `--osm-detail` | `osm_detail` | `standard` | How much map data goes into one map |
| `--config` | | | Use this file and no other |
| `--version` | | | Show the version and exit |

With HTTP, clients connect to `http://<host>:<port>/mcp`.

> [!WARNING]
> There is no authentication. If you change `--host`, everyone on that network can use the server, and the check of the `Host` header (against DNS rebinding) stops working. Read [SECURITY.md](../SECURITY.md) first.

### Configuration file

The first of these files is used. Options on the command line always win.

| | Linux, macOS | Windows |
|---|---|---|
| One user | `~/.config/pinmap-mcp/config.toml` | `%APPDATA%\pinmap-mcp\config.toml` |
| All users | `/etc/pinmap-mcp/config.toml` | `%PROGRAMDATA%\pinmap-mcp\config.toml` |

```toml
port = 8000
osm_zoom = 14
osm_detail = "standard"
```

[packaging/config.toml](../packaging/config.toml) shows all settings. `transport` is only an option, because a service and stdio clients may share one file. The NixOS module does not read these files.

## Map of Japan

| `japan_map` | Map | Good for |
|---|---|---|
| `gsi` (default) | GSI, the Geospatial Information Authority of Japan. The browser loads it | The most detailed map without any download, and aerial photos |
| `osm` | OpenStreetMap, from the data on the server | The same look as other countries. The browser sends nothing to GSI once the data is ready |

With `osm`, set `osm_zoom` to 14 to see all streets. The default 8 shows only towns and highways. Until the data is ready, Japan uses the GSI map.

## Data for places outside Japan

Maps outside Japan, and maps of Japan with `japan_map = "osm"`, are drawn from [OpenStreetMap](https://www.openstreetmap.org/) data on the disk of the server, not from public map servers. The source is the daily build of [Protomaps](https://docs.protomaps.com/basemaps/downloads), for the whole world, or [only for the areas that are shown](#download-only-what-is-shown).

### Zoom level

| `osm_zoom` | Size | What you see |
|---|---|---|
| `0` | 0 | Nothing is downloaded. Only a rough map from GSI |
| `6` | 0.05 GB | Countries and large cities |
| `8` (default) | 0.6 GB | Towns and highways |
| `10` | 4 GB | Main roads |
| `12` | 18 GB | Most streets |
| `13` | 36 GB | Smaller streets |
| `14` | 70 GB | All streets, with buildings |
| `15` | 140 GB | The same with more accurate shapes |

The sizes are for the whole world. They are from a build in December 2026 and grow slowly.

- The download runs in the background. Until it ends, maps outside Japan are rough and show the progress
- An interrupted download continues on the next start. The source keeps a build for about a week, and after that the download starts over
- It stops before it starts if less than 2 GB would stay free
- A higher `osm_zoom` downloads everything again, and the old data is deleted when the new data is ready. A lower one keeps the existing data
- There are no automatic updates. To get newer data, stop the server, delete the `osm-*.pmtiles` file and start it again

### Download only what is shown

With `osm_download = "on-demand"`, the server does not download the whole world. When a map is shown, it downloads only the tiles around the pins, up to zoom 15.

```toml
osm_download = "on-demand"
osm_cache_days = 30
```

- The result contains every zoom level under the pins, as far as [`osm_detail`](#detail) allows, so zooming needs no network. For Japan, this also needs `japan_map = "osm"`, because the browser loads the GSI map
- The first map of an area takes a few seconds longer. After 20 seconds, the server shows what it has. After that, the area works without a network
- The tiles are kept in `tiles` in the [data directory](#where-the-data-is-kept). One area needs a few MB
- Every use of a tile keeps it for another `osm_cache_days` days. Tiles that were not used for that long are deleted when the server starts, and then once a day
- To delete them right away, run `pinmap-mcp --osm-gc`. Add `--osm-cache-days 7` to delete everything that was not used for 7 days. Run it as the user of the server
- Tiles in use are never updated. To get newer data, delete the `tiles` directory
- Data that was downloaded with `auto` is not used, and not deleted. Delete the `osm-*.pmtiles` file to free the space

> [!NOTE]
> Protomaps learns which areas you look at ([SECURITY.md](../SECURITY.md#privacy)). It also [discourages](https://docs.protomaps.com/basemaps/downloads) using its files directly as a map server, so this is meant for personal use. For many users, download the whole world.

### Where the data is kept

| | Default |
|---|---|
| Linux | `~/.local/share/pinmap-mcp` |
| macOS | `~/Library/Application Support/pinmap-mcp` |
| Windows | `%LOCALAPPDATA%\pinmap-mcp` |
| systemd service, NixOS | `/var/lib/pinmap-mcp` |

Several servers can share one directory. Only one of them downloads.

### Detail

The map data around the pins travels inside the result of the tool. `osm_detail` limits its size.

| `osm_detail` | Limit for one map | Use it when |
|---|---|---|
| `performance` | 0.35 MB | The browser or the network is slow |
| `standard` | 0.7 MB | Normally. It fits in the default limit of LibreChat (1 MB) |
| `quality` | 3 MB | You want more streets around the pins. [LibreChat needs a setting](#librechat) |

When the limit is reached, the map gets coarser away from the pins. Places that are close together get the best map.

## Run as a service

All of these listen on `http://127.0.0.1:8000/mcp` by default.

### Debian, Ubuntu and Arch Linux

```sh
sudo apt install ./<file>.deb            # Debian, Ubuntu
cd packaging/arch && makepkg -si         # Arch Linux, in a clone
```

This installs everything into `/opt/pinmap-mcp`, without touching the Python packages of the system. Edit `/etc/pinmap-mcp/config.toml`, then start **one** of these:

| Command | Behavior |
|---|---|
| `systemctl enable --now pinmap-mcp.service` | Always runs. The download starts right away |
| `systemctl enable --now pinmap-mcp.socket` | Starts on the first connection, and the download starts then. The address is in the socket unit, not in `config.toml` |

To change the address of the socket, run `systemctl edit pinmap-mcp.socket`:

```ini
[Socket]
ListenStream=
ListenStream=127.0.0.1:9000
```

On Arch Linux, the compiled libraries belong to one minor version of Python, so build the package again when Python goes from 3.14 to 3.15, for example.

### Other Linux systems

The units in [packaging/systemd](../packaging/systemd) also work elsewhere. Copy them to `/etc/systemd/system`, and change the path in `ExecStart` to your command.

### NixOS

```nix
{
  inputs.pinmap-mcp.url = "git+https://github.com/heognito/pinmap-mcp";

  outputs = { nixpkgs, pinmap-mcp, ... }: {
    nixosConfigurations.<name> = nixpkgs.lib.nixosSystem {
      modules = [
        pinmap-mcp.nixosModules.default
        {
          services.pinmap-mcp = {
            enable = true;
            port = 8000;
            socketActivation = true; # false: always runs
            japanMap = "gsi"; # "osm": OpenStreetMap in Japan too
            osm.zoom = 14;
            osm.detail = "standard";
          };
        }
      ];
    };
  };
}
```

- `pinmap-mcp-download` downloads the data in the background after `nixos-rebuild` and after boot, also with `socketActivation`. See the progress with `journalctl -fu pinmap-mcp-download`
- `osm.download = "on-demand"` [downloads only what is shown](#download-only-what-is-shown), and `osm.cacheDays` sets how long it is kept. There is no `pinmap-mcp-download` then
- The server itself has no internet access while `host` is the local computer, except with `on-demand`

## Client setup

### stdio

For clients that have `mcpServers` in their settings file:

```json
{
  "mcpServers": {
    "map": {
      "command": "uvx",
      "args": ["pinmap-mcp"]
    }
  }
}
```

[.mcp.json](../.mcp.json) in this repository is a working sample. Clients that read this file, such as Claude Code, offer the server when you open a clone. It runs the code of the clone, and downloads only 0.05 GB of map data (`--osm-zoom 6`).

### LibreChat

Tested with v0.8.9. Start the server over HTTP first.

```sh
pinmap-mcp --transport streamable-http --port 8000
```

`librechat.yaml`:

```yaml
mcpSettings:
  # Turn on MCP Apps (views inside the chat)
  apps: true
  # LibreChat refuses connections to internal addresses by default
  allowedAddresses:
    - "127.0.0.1:8000"

mcpAppSandbox:
  # Views must be on another domain than LibreChat itself
  url: "https://<domain for views>/api/mcp/sandbox"
  # How many views can be open at the same time (default: 3). Far apart places need one map each
  maxActiveViews: 8
  # Only for --osm-detail quality (default: 1048576)
  maxPersistedAppBytes: 4194304

mcpServers:
  map:
    type: streamable-http
    title: "Map"
    url: "http://127.0.0.1:8000/mcp"
```

Also set the environment variable `MCP_SANDBOX_FRAME_ANCESTORS` to the URL of LibreChat (`https://<domain of LibreChat>`). The domain for views must forward to `/api/mcp/sandbox` of the same LibreChat.

If LibreChat runs in a container, `127.0.0.1` inside it is not the host. Use the network of the host, or an address that the container can reach.

## Tools

### `show_map`

Shows places as numbered pins on a map.

| Argument | Type | Required | Description |
|---|---|---|---|
| `places` | array | Yes | 1 to 50 places, numbered in this order |
| `places[].name` | string | Yes | Name of the pin. Cut after 100 characters |
| `places[].lat` | number | Yes | Latitude, -90 to 90 |
| `places[].lng` | number | Yes | Longitude, -180 to 180 |
| `places[].note` | string | No | Short text in the popup. Cut after 300 characters |
| `connect` | boolean | No | `true` connects the places with straight lines in order. These are not real routes |

```json
{
  "places": [
    { "name": "Eiffel Tower", "lat": 48.8584, "lng": 2.2945 },
    { "name": "Louvre Museum", "lat": 48.8606, "lng": 2.3376, "note": "Closed on Tuesdays" }
  ],
  "connect": true
}
```

The result has three parts:

- `content`: a list of the places that are shown, as text for the model
- `structuredContent`: the checked `places` and `connect`, for the view
- `_meta["pinmap-mcp/osm"]`: the map around the pins if a place is outside Japan, or with `japan_map = "osm"`, for the view. Clients do not give `_meta` to the model

All places must be **within 150 km of each other**. If not, no map is shown, and the error lists the groups. The model then calls the tool once for each group, which gives separate maps.

### `check_map_fit`

Takes the same `places` and shows nothing to the user. Models can use it to plan the maps before they call `show_map`.

| Result | `structuredContent` |
|---|---|
| They fit on one map | `{"fits": true, "maps": [["Eiffel Tower", "Louvre Museum"]]}` |
| They are too far apart | `{"fits": false, "maps": [["Eiffel Tower"], ["Big Ben"]]}` |

### Errors

Errors tell the model how to fix them.

| Mistake | Example |
|---|---|
| Latitude and longitude are swapped | `places[0]: lat must be between -90 and 90, but it is 139.76. You probably swapped lat and lng.` |
| Both coordinates are 0 | `places[0]: lat and lng are both 0. Look up the real coordinates first.` |
| The name is empty | `places[0]: name is empty.` |
| No places, or more than 50 | `places must have 1 to 50 items, but it has 0.` |
| Too far apart (`show_map`) | `No map was shown. These places are more than 150 km apart. Call show_map 2 times, once for each map, with only its places. Map 1: Eiffel Tower. Map 2: Big Ben.` |

A swap is not noticed if both numbers are between -90 and 90.

## What to tell the model

This server does not search for places. Without a search tool, models use coordinates from memory, which can be wrong. Combine it with a search tool that returns coordinates, and add this to the instructions of your client (a system prompt or a skill):

```text
To show places on a map, first get the coordinates from <your place search tool>, then call show_map with all the places of one area. Call it once for each area if they are far apart. Never guess coordinates, and never write map code yourself.
```

## What the map shows

| Place | Map | Deepest zoom |
|---|---|---|
| Japan (`gsi`) | GSI standard map or aerial photos | 18 (buildings) |
| Other countries, and Japan (`osm`), with data | OpenStreetMap, only around the pins | Up to 4 levels deeper than the data, at most 18 |
| Other countries, without data | Rough GSI map | 10 (shapes of regions) |
