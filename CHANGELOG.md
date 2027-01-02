# Changelog

[日本語](docs/ja/changelog.md)

The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/). [CONTRIBUTING.md](CONTRIBUTING.md#versions) explains the version numbers.

## 1.2.0 - 2027-01-02

### Added

- The server is on PyPI, so `uvx pinmap-mcp` starts it

### Removed

- Packages for 32-bit ARM (armhf). 1.1.1 is the last version with them

### Fixed

- The download stopped instead of trying again when a network answered with another page, such as a login page
- The download did not start when the record of an unfinished download was broken
- `show_map` failed when the map data on the disk was broken. Now it shows the rough map

## 1.1.1 - 2026-12-31

### Fixed

- The buttons for Google Maps and Apple Maps, and the links to the sources of the maps, did nothing in LibreChat, because it opens only links to declared sites. Maps that are already in a chat do not change
- If a client refuses to open a link, the pin now says so

## 1.1.0 - 2026-12-31

### Added

- `osm_download = "on-demand"`: downloads only the areas that are shown, with every zoom level, instead of the whole world. Protomaps then learns which areas these are
- Setting `osm_cache_days`: deletes the tiles of these areas when they were not used for 30 days. Every use starts the time again
- Option `--osm-gc`: deletes the unused tiles right away
- `osm.download` and `osm.cacheDays` in the NixOS module

## 1.0.1 - 2026-12-31

The first version.

### Added

- Tool `show_map`: shows 1 to 50 places as numbered pins, and can connect them in order with straight lines
- Tool `check_map_fit`: tells whether places fit on one map, and how to split them if not
- Maps of Japan from GSI, as a standard map or aerial photos
- Maps of other countries from OpenStreetMap data, which the server downloads in the background. The zoom level can be chosen
- Setting `japan_map` to draw Japan with OpenStreetMap too
- Three levels of detail for the map data in a result: `performance`, `standard` and `quality`
- The map page in English and Japanese, following the browser
- Buttons to open a pin in Google Maps or Apple Maps
- Errors that tell the model how to fix its mistake, such as swapped coordinates
- `stdio` and `streamable-http` transports, and a configuration file
- systemd units, either always running or started by a socket
- Packages for Debian, Ubuntu and npm on amd64, arm64 and 32-bit ARM, with Python inside
- Installation with uv, Nix (with a NixOS module) and a package for Arch Linux
- Documents in English and Japanese, and a tool that generates the GitHub wiki from them
