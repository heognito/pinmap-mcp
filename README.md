# pinmap-mcp

[日本語版はこちら](README.ja.md)

An MCP server that shows a map with pins inside your AI chat. Ask "Show the Eiffel Tower and the Louvre on a map", and an interactive map appears in the conversation.

| Overseas (OpenStreetMap) | Japan (GSI) |
|---|---|
| ![A map of Paris with three numbered pins. The popup of the first pin has buttons for Google Maps and Apple Maps](docs/images/overseas.jpg) | ![A map of Tokyo with three numbered pins, connected by lines in order](docs/images/map.jpg) |

<sub>Left: © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), drawn with [Protomaps](https://protomaps.com). Right: [GSI Tiles](https://maps.gsi.go.jp/development/ichiran.html) (standard map) by the Geospatial Information Authority of Japan. Pins and lines were added to both.</sub>

## Features

- **Hard to get wrong**: the model passes only names and coordinates. It never writes map URLs or page code
- **No API key**: maps of Japan come from the Geospatial Information Authority of Japan (GSI), and maps of other countries from OpenStreetMap data on your own disk. You can [use OpenStreetMap for Japan too](docs/usage.md#map-of-japan)
- **Works without extra requests**: the map around the pins is part of the result, so any client with MCP Apps can show it
- **One map per area**: places that are far apart go on separate maps
- **Continue in your usual app**: every pin has buttons for Google Maps and Apple Maps, large enough for phones

## Not a good fit for

- Searching for places or giving directions. Get the coordinates from another tool first
- A free look around the world. Outside Japan, the map covers only the surroundings of the pins

The map page is in English or Japanese, following your browser. Names on the OpenStreetMap map follow it too, or are in the local language if there is no translation. The GSI map is always in Japanese.

## Getting started

You need a client that supports [MCP Apps](https://modelcontextprotocol.io/extensions/apps/overview), and [uv](https://docs.astral.sh/uv/). Add this to the settings of your client.

```json
{
  "mcpServers": {
    "map": {
      "command": "uvx",
      "args": ["--from", "git+https://github.com/heognito/pinmap-mcp", "pinmap-mcp"]
    }
  }
}
```

> [!IMPORTANT]
> The first start downloads **0.6 GB** of OpenStreetMap data in the background. Until it ends, maps outside Japan are only rough. To see streets, choose a [deeper zoom level](docs/usage.md#data-for-places-outside-japan) (up to 70 GB or more). To download [only the areas that are shown](docs/usage.md#download-only-what-is-shown), add `"--osm-download", "on-demand"` to `args`. To download nothing, add `"--osm-zoom", "0"`.

To run it over HTTP:

```sh
uvx --from git+https://github.com/heognito/pinmap-mcp pinmap-mcp --transport streamable-http --port 8000
# Connect to http://127.0.0.1:8000/mcp
```

There is no authentication, so do not expose the server to a network as it is. See [SECURITY.md](SECURITY.md).

There are also [packages for Debian, Ubuntu and npm](../../releases/latest), and a [package for Arch Linux, systemd units and a NixOS module](docs/usage.md#run-as-a-service).

### Supported clients

The map page is tested in the same kind of frame, with the same restrictions, as LibreChat v0.8.9. For other clients, see the [official support matrix](https://modelcontextprotocol.io/extensions/client-matrix). Clients without MCP Apps receive a list of the places as text instead of a map.

## Tools

| Tool | What it does |
|---|---|
| `show_map` | Shows 1 to 50 places as numbered pins on a map |
| `check_map_fit` | Tells whether places fit on one map, and how to split them if not |

```json
{
  "places": [
    { "name": "Eiffel Tower", "lat": 48.8584, "lng": 2.2945 },
    { "name": "Louvre Museum", "lat": 48.8606, "lng": 2.3376, "note": "Closed on Tuesdays" }
  ],
  "connect": true
}
```

`note` (a short text) and `connect` (straight lines in order) are optional. See [docs/usage.md](docs/usage.md#tools) for details.

## Documentation

| Document | Contents |
|---|---|
| [docs/usage.md](docs/usage.md) | Installation, settings, map data, clients and tools |
| [docs/troubleshooting.md](docs/troubleshooting.md) | When something does not work |
| [docs/architecture.md](docs/architecture.md) | How it works, and why |
| [SECURITY.md](SECURITY.md) | What is protected, what is not, and privacy |
| [CONTRIBUTING.md](CONTRIBUTING.md) | Development, branches, commits and releases |
| [CHANGELOG.md](CHANGELOG.md) | Changes in each version |

## License

[MIT License](LICENSE). The bundled JavaScript libraries and the maps have their own terms, listed in [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md). Do not remove or hide the credits on the map.
