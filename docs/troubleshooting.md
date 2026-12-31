# Troubleshooting

[日本語](ja/troubleshooting.md)

## There is only text, no map

The client does not support MCP Apps, or they are turned off.

- Look up your client in the [support matrix](https://modelcontextprotocol.io/extensions/client-matrix)
- LibreChat needs `mcpSettings.apps` and `mcpAppSandbox.url` ([usage.md](usage.md#librechat))
- With `osm_detail = "quality"`, LibreChat shows no map outside Japan unless you raise `maxPersistedAppBytes`

## Japan: pins but no map behind them

The browser cannot load images from GSI.

1. Open <https://cyberjapandata.gsi.go.jp/xyz/std/5/28/12.png> in the same browser. If it fails, the network or an extension such as an ad blocker stops it.
2. If it opens, look at the console of the developer tools. An error about `Content Security Policy` means that the client does not support `resourceDomains` in `_meta.ui.csp`.

## Outside Japan: the map is rough

Look at the message at the bottom right of the map.

| Message | Meaning | What to do |
|---|---|---|
| Preparing the detailed map, Preparing OpenStreetMap | The map data is not ready yet | Wait. If the percentage does not change, [look at the log](#the-download-does-not-finish). Maps that are already in the chat do not change, so ask again |
| Small roads are left out | The data has no small streets | Raise [`osm_zoom`](usage.md#zoom-level). With 12 or more, use a higher [`osm_detail`](usage.md#detail) or fewer places on one map |
| Only a rough map outside Japan | There is no map data | Do not set `osm_zoom` to 0. With `on-demand`, look for `Cannot download a part of the map` in the log, and check the connection to `https://build.protomaps.com`. Otherwise, the client may drop `_meta` from results |

You can always open Google Maps or Apple Maps from the pin.

## Outside Japan: the map stops moving

This is intended. The result contains only the surroundings of the pins.

## The buttons on a pin do nothing

The client opens the links, not the map itself.

- If the pin says "This app did not open the link", the client refused it. Copy the link as described below
- Versions before 1.1.1 did not declare the links, so LibreChat refused them. Update, restart the server and ask for the map again. Maps that are already in the chat keep the old declaration
- The browser may block the new tab. Allow pop-ups for the site of the client
- Press and hold the button, or right-click it, to copy the link

## The download does not finish

Messages are in the log of the server (stderr, or `journalctl -u pinmap-mcp`. On NixOS, `journalctl -u pinmap-mcp-download`).

| Message | What to do |
|---|---|
| `Not enough disk space` | Free some space, or choose a lower `osm_zoom` or another `osm_dir` |
| `Download interrupted` | Nothing. It tries again and continues where it stopped |
| `The download failed too many times` | Check the connection to `https://build.protomaps.com`, then restart the server. It continues |
| `Starting over` | Nothing. The source replaced the file, so the download starts from the beginning |
| `Another process is downloading` | Nothing. Another server uses the same directory |

## A pin is in the wrong place

The server uses the coordinates from the model as they are. Often the model wrote them from memory. Combine the server with a search tool that returns coordinates, and tell the model not to guess ([usage.md](usage.md#what-to-tell-the-model)).

## The first call fails with "too far apart"

This is intended. Places that are more than 150 km apart go on separate maps, and the error tells the model how to split them. If it happens often, tell the model to call `show_map` once for each area.

## The model writes its own map page

Add to the instructions of the client that maps are shown with `show_map`, without writing code.

## `421 Invalid Host header`

The server listens on `127.0.0.1`, but the client uses another name, such as a domain. The server refuses this to prevent DNS rebinding.

- On the same computer, connect to `http://127.0.0.1:<port>/mcp` or `http://localhost:<port>/mcp`
- Behind a reverse proxy, change the `Host` header to `127.0.0.1:<port>`. In nginx: `proxy_set_header Host 127.0.0.1:8000;`

## `address already in use`

Another program uses the port. Choose another one with `--port`.

## Report a problem

Open an issue with the version (`pinmap-mcp --version`), the client and its version, the arguments of `show_map`, and the log of the server. Remove names and coordinates that you want to keep private.
