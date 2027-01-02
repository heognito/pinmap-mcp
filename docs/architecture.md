# Architecture

[日本語](ja/architecture.md)

For people who change the code. It also explains why things are the way they are.

## Overview

```text
                       Protomaps ──(once, in the background)──▶ map data on disk
                                                                     │
model ──(names, coordinates)──▶ pinmap-mcp ◀──────(area around the pins)
                                     │
                    (checked values + map outside Japan + URI of the view)
                                     ▼
                                  client ── shows the view (map.html) in a frame
                                                     │
                                   browser ──(map images of Japan)──▶ GSI
```

1. The client calls `show_map`. The tool has the URI of the view in `_meta.ui.resourceUri`.
2. The server checks the coordinates and returns them in `structuredContent`. If a place is outside Japan, or with `japan_map = "osm"`, it adds the map around the pins to `_meta`.
3. The client reads `ui://pinmap-mcp/map.html` and shows it in an isolated frame (iframe).
4. The view talks to the client as defined by [MCP Apps](https://github.com/modelcontextprotocol/ext-apps/blob/main/specification/2026-01-26/apps.mdx), receives the result, and draws the map.

## Reasons for the design

**Let the model write as little as possible.** Models that wrote whole map pages sometimes invented URLs of map servers that do not exist. URLs and code are fixed here, and the model passes only what changes.

**The view is one HTML page.** The libraries are inside it. A changed file on a CDN cannot affect it, and the client must allow loading from only one site.

**The map outside Japan is part of the result.** The view could also ask the server for tiles while the user moves the map, but clients differ in what they allow: LibreChat asks the user before every tool call from a view, limits the number of requests, and has no requests at all in read-only views. Data in the result works everywhere, and old conversations keep their maps. The price is that the map covers only the surroundings of the pins.

**One map for one area.** The size of a result is limited, so a map of two cities far apart would be rough in both. One tool call can show only one view, so the server returns an error with the groups, and the model calls the tool once for each.

**OpenStreetMap data is downloaded, not loaded from public servers.** The tile servers of OpenStreetMap require a Referer, which isolated frames do not send, and they are not meant for distributed software. Local data also keeps private what users look at.

**The data is a map of the whole world up to one zoom level.** In the file of Protomaps, tiles are sorted by zoom. Everything up to a zoom is one continuous range, so a single request that can be continued is enough, without other tools.

**Single tiles are only an option.** `osm_download = "on-demand"` saves disk space, but Protomaps then learns which areas are shown, and does not want its files to be used as a map server. So the default stays the whole world, and every tile is kept to be requested only once.

**The OpenStreetMap map is drawn on a canvas.** MapLibre needs a worker from `blob:`, which some clients forbid (such as LibreChat v0.8.9). protomaps-leaflet needs no worker.

**Japan uses the map of GSI by default.** It is more detailed there, and it needs no download. GSI does not allow saving tiles without an application in some cases, so the browser loads them directly. `japan_map = "osm"` draws Japan like other countries: `osm_map` in `server.py` then also cuts out places in Japan, and `japan` in the result tells the view to leave GSI out.

## Files

| File | Role |
|---|---|
| `src/pinmap_mcp/server.py` | Tools, checks, the page of the view, the command |
| `src/pinmap_mcp/config.py` | Configuration file |
| `src/pinmap_mcp/geo.py` | Distances, groups of places, whether a place is in Japan |
| `src/pinmap_mcp/store.py` | Directory with the map data, and the download |
| `src/pinmap_mcp/cache.py` | Downloads single tiles on demand, and deletes unused ones |
| `src/pinmap_mcp/pmtiles.py` | Reads and writes PMTiles |
| `src/pinmap_mcp/tiles.py` | Cuts out the map around the pins |
| `src/pinmap_mcp/map.html` | View: messages with the client, map, pins |
| `src/pinmap_mcp/vendor/` | Bundled Leaflet and protomaps-leaflet. Do not change them |
| `tests/test_view.py` | Runs the view in a frame with the same restrictions as a real client |
| `tests/fake_osm.py` | Small fake map data and a fake download server |
| `packaging/` | Example settings, systemd units, packages for Arch Linux, Debian and npm |
| `package.nix`, `nixos-module.nix`, `flake.nix` | Nix. Uses the libraries of nixpkgs, not `uv.lock` |
| `.github/workflows/` | Tests, the release with its packages, and the upload to PyPI |
| `tools/release_notes.py` | Writes the text of a release |
| `tools/pypi_readme.py` | Makes the links in the README absolute for the page on PyPI |
| `tools/build_wiki.py` | Makes the pages of the GitHub wiki from these documents |

`load_html` replaces `/*__LEAFLET_CSS__*/` and similar markers in `map.html` when the server starts.

## Map data

### Download

`store.py` does this:

1. Choose the newest build with schema 4 from the list of builds.
2. Read the header and the directories, and keep only the rows up to the wanted zoom. The last directory is written again without the higher zooms.
3. Check the free disk space.
4. Write the new header and directories to `download.part`, then add the tile data with one range request. `If-Match` makes sure that the file has not changed.
5. Read two tiles as a check, then rename the file to `osm-<date>-z<zoom>.pmtiles`.

When the connection breaks, the size of `download.part` tells where to continue. A file lock keeps other processes from downloading at the same time. The server looks for the file on every call, so it finds new data without a restart.

### Download on demand

With `osm_download = "on-demand"`, `TileCache` in `cache.py` takes the place of `Archive`:

1. `cut_out` passes its list of tiles to `available`, which downloads missing ones in groups of 8. It stops when the map is full, so tiles that do not fit are mostly not downloaded.
2. The position of a tile comes from the directories of the newest build, which stay in memory. When the build is gone, the server looks for the newest one again.
3. Each tile is saved without changes as `tiles/<z>/<x>/<y>.mvt.gz`, first under another name, so that other processes never see half a tile. An empty tile means that the source has none.
4. The modification time of the file is the last use. `available` sets it for every map, also when `_packed` has the tile in memory.
5. `collect_garbage` deletes files that are older than `osm_cache_days`. A thread runs it at the start and then once a day.

### Cutting out the map

`cut_out` in `tiles.py` adds tiles in this order until the limit of `osm_detail` is reached:

1. Coarse tiles for the area that is visible after zooming out twice. The user cannot move the map out of it.
2. Tiles for the first look.
3. Tiles right under each pin, up to the deepest zoom.
4. Their neighbors.

On demand, step 3 comes before step 2 and includes every zoom, so that users can zoom in on a pin without a network.

Before that, each tile gets smaller:

- Layers and attributes that the view does not draw are removed. The original tiles have names in more than 30 languages
- Coordinates are rounded to one pixel, except in the deepest zoom

Where a tile is missing, `osmSource` in `map.html` enlarges the smallest tile that contains it, so there are no holes.

## View

### Messages

The view does not use an SDK. It implements only what it needs.

| Direction | Message | Purpose |
|---|---|---|
| View → client | `ui/initialize`, `ui/notifications/initialized` | Greeting |
| Client → view | `ui/notifications/tool-result` | Receive the result and show the map |
| Client → view | `ui/notifications/tool-cancelled` | Tell the user that it was cancelled |
| Client → view | `ui/resource-teardown`, `ping` | Answer with an empty result |
| View → client | `ui/notifications/size-changed` | Ask for the needed height |
| View → client | `ui/open-link` | Ask to open a link, which the frame cannot do itself. If the client refuses, the popup says so |

### Layers

| Situation | Bottom | Top |
|---|---|---|
| All places are in Japan | GSI world map, zoom 2 to 10 (9 and 10 are stretched) | GSI map of Japan, zoom 9 to 18 |
| With OpenStreetMap data | OpenStreetMap | GSI map of Japan, only if a pin is in Japan and only for tiles inside Japan. Nothing with `japan_map = "osm"` |
| Outside Japan without data | GSI world map, zoom 2 to 10 | |

`inJapan` decides roughly whether a point is in Japan. It can be wrong near the border, which changes only the kind of map, never the position of a pin. `in_japan` in `geo.py` is the same rule, and a test compares them.

### Credits

The credits of GSI and OpenStreetMap are always visible at the bottom right. The standard map of GSI at small scales also needs the credit of its shoreline data. The terms of use require them, so do not remove or hide them ([THIRD_PARTY_NOTICES.md](../THIRD_PARTY_NOTICES.md)).

### Phones

Buttons in the popup, its close button and the zoom buttons are at least 44 px. The first zoom is chosen so that all pins fit on a phone.

## Security in the code

[SECURITY.md](../SECURITY.md) lists what is protected and what is not. The code does it like this:

- `_meta.ui.csp` allows loading only from GSI. The sites of the links are in `frameDomains`, because LibreChat opens only links to declared sites. This field allows the least: it does not let the site run scripts in the view. There are no `connectDomains`, so code in the view cannot connect to anything
- Names and notes from the model go into the page with `textContent`, never as HTML
- The view builds the URLs of links from checked numbers. It does not accept URLs from the model
- The view ignores messages that do not come from the client (the parent frame)
