# Third-party notices

[日本語](docs/ja/third-party-notices.md)

pinmap-mcp itself is licensed under the [MIT License](LICENSE). It includes or uses the following third-party material, which has its own terms.

## Included in this package

### Leaflet 1.9.4

- Source: <https://github.com/Leaflet/Leaflet>
- Files: `src/pinmap_mcp/vendor/leaflet/` (unmodified). They are also embedded in the map page that the server sends to MCP clients.
- License: BSD-2-Clause, in [LICENSE](src/pinmap_mcp/vendor/leaflet/LICENSE)

### protomaps-leaflet 5.1.0

- Source: <https://github.com/protomaps/protomaps-leaflet>
- Files: `src/pinmap_mcp/vendor/protomaps-leaflet/` (the script is unmodified). It is also embedded in the map page.
- License: BSD-3-Clause, in [LICENSE](src/pinmap_mcp/vendor/protomaps-leaflet/LICENSE)
- The script contains other libraries under BSD-3-Clause, ISC and MIT. Their names and licenses are in [LICENSE.dependencies.txt](src/pinmap_mcp/vendor/protomaps-leaflet/LICENSE.dependencies.txt).

## Downloaded at run time, not included

### OpenStreetMap data, built by Protomaps

- Data: © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), under the [Open Database License (ODbL) 1.0](https://opendatacommons.org/licenses/odbl/1-0/)
- Build: [Protomaps](https://docs.protomaps.com/basemaps/downloads) daily basemap. It also contains data from other sources, such as [Natural Earth](https://www.naturalearthdata.com/) (public domain). See the [list by Protomaps](https://docs.protomaps.com/basemaps/downloads)

The server downloads the data to its own disk, and puts the part around the pins into the result of the tool. The map page shows the credit "© OpenStreetMap contributors" with a link to the license, so **do not remove or hide the credit**. If you pass the downloaded data on to others, the ODbL applies to it.

## Loaded at run time, not included

### GSI Tiles (地理院タイル)

- Provider: Geospatial Information Authority of Japan (国土地理院)
- Tiles: `std` (standard map) and `seamlessphoto` (aerial photos)
- List and terms of each tile: <https://maps.gsi.go.jp/development/ichiran.html>
- Terms of use: <https://www.gsi.go.jp/kikakuchousei/kikakuchousei40182.html>

The browser of each user loads the tiles directly from GSI. GSI requires a credit with a link to the tile list. The map page shows it, so **do not remove or hide the credit**. Saving tiles, or using them in another way than loading them in real time, may need an application under the Survey Act (測量法). See the [Q&A by GSI](https://www.gsi.go.jp/LAW/2930-qa.html).

At small scales, the standard map also uses this source, which the map page shows as well:

> Shoreline data is derived from: United States. National Imagery and Mapping Agency. "Vector Map Level 0 (VMAP0)." Bethesda, MD: Denver, CO: The Agency; USGS Information Services, 1997.

## Dependencies installed separately

Python and its packages are not included in the source code and the wheel. The installer downloads them, each under its own license. The only direct dependency is [mcp](https://github.com/modelcontextprotocol/python-sdk) (MIT). To list all of them, run `uv tree --no-dev`.

The `.deb` and npm packages contain them. The licenses of Python, from [python-build-standalone](https://github.com/astral-sh/python-build-standalone), are in `PYTHON_LICENSES.txt`, and those of the Python packages in their `*.dist-info` directories.

## Trademarks

Google Maps is a trademark of Google LLC. Apple Maps is a trademark of Apple Inc. OpenStreetMap is a trademark of the OpenStreetMap Foundation. pinmap-mcp only links to these services or uses their data, and is not affiliated with or endorsed by Google, Apple, GSI, Protomaps or the OpenStreetMap Foundation.
