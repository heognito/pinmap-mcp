# Security

[日本語](docs/ja/security.md)

## Reporting a vulnerability

Please do not open a public issue or pull request. Use [private vulnerability reporting](https://docs.github.com/en/code-security/security-advisories/guidance-on-reporting-and-writing-information-about-vulnerabilities/privately-reporting-a-security-vulnerability) on GitHub. Only you and the maintainers can read the report until a fix is published.

1. Open the "Security and quality" tab of this repository on GitHub.
2. Click "Report a vulnerability" and fill in the form, in English or Japanese.

Please include:

- The impact (what an attacker can do)
- The steps to reproduce it, and the version (`pinmap-mcp --version`)
- The client and its version (for example LibreChat v0.8.9)

Only the latest version receives fixes.

## What is protected

| Risk | Protection |
|---|---|
| Text from the model runs as code | Names and notes are only treated as text. The tests of the view check this |
| The view sends information out | The view can load only images from GSI. The sites of its links (Google, Apple and the sources of the maps) are declared too, but only as frames, which the view does not use. All connections from its code are forbidden |
| A malicious page uses the server on your computer (DNS rebinding) | While the server listens on `127.0.0.1`, it refuses requests with another `Host` header |
| Changed files at a source | The JavaScript libraries are bundled, and no external code is loaded. `uv.lock` and `flake.lock` pin versions and hashes. Map data comes over HTTPS and is only drawn, never run |

The server writes files only in the directory for map data, and connects only to Protomaps to download it. It handles no secrets.

The client enforces the restrictions on the view, based on `_meta.ui.csp` of MCP Apps. They do not work in clients that ignore it.

## What is not protected

- **There is no authentication or encryption.** To use the server from other computers, put it behind a reverse proxy with authentication and HTTPS, or inside a VPN
- **With a `--host` other than `127.0.0.1` and `localhost`, the `Host` header is not checked**
- **There is no limit on the number of calls**
- **The checksum of the map data is not verified.** The published checksums are only for the whole file, but the server downloads a part

## Privacy

| Who | What they learn | When |
|---|---|---|
| GSI | The area of the map, your IP address, the kind of browser | When a map of Japan is shown, or any map without OpenStreetMap data. With `japan_map = "osm"`, only until the data is ready |
| Protomaps | The IP address of the server and the chosen zoom level | When the map data is downloaded. They do not learn which places you look at, except with `osm_download = "on-demand"`: then they learn the areas of new maps |
| Google, Apple | The coordinates (Apple also the name) | When you press the button on a pin |
| The client and the provider of the model | Names, coordinates and notes | When the tool is used. The provider decides what happens to them |

The log of the server contains connections, and the values of arguments that caused errors, such as coordinates. Keep this in mind for places like your home.
