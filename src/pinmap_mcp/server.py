"""MCP server that shows maps.

The model passes only names and coordinates. The map source and the code of the view are fixed here.
The view (map.html) is shown inside the chat with MCP Apps.
For Japan, the browser loads map images directly from GSI (Geospatial Information Authority of Japan).
For other countries, the server cuts the area around the pins out of local OpenStreetMap data (store.py)
and puts it in the result. With --japan-map osm, it does the same for Japan.
With --osm-download on-demand, it downloads only the tiles of these areas (cache.py).
"""

import argparse
import logging
import math
import os
import socket
import sys
import threading
from importlib.metadata import version
from importlib.resources import files
from pathlib import Path
from typing import Annotated

from mcp.server.apps import Apps, ResourceCsp
from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp.types import CallToolResult, TextContent, ToolAnnotations
from pydantic import BaseModel, Field

from pinmap_mcp import config
from pinmap_mcp.cache import TileCache
from pinmap_mcp.geo import MAX_DISTANCE_KM, group_nearby, in_japan, unwrap
from pinmap_mcp.pmtiles import FormatError
from pinmap_mcp.store import MAX_ZOOM, DownloadError, Store, default_directory
from pinmap_mcp.tiles import DETAILS, Detail, cut_out

logger = logging.getLogger(__name__)

RESOURCE_URI = "ui://pinmap-mcp/map.html"
# The only external site that the view may load from. Keep it equal to TILE_ORIGIN in map.html
TILE_ORIGIN = "https://cyberjapandata.gsi.go.jp"
# Sites that the links in map.html lead to. LibreChat opens only links to declared sites
LINK_ORIGINS = [
    "https://www.google.com",
    "https://maps.apple.com",
    "https://maps.gsi.go.jp",
    "https://www.openstreetmap.org",
    "https://protomaps.com",
]

# Where the OpenStreetMap map goes in _meta, which reaches the view but not the model.
# Keep it equal to OSM_META in map.html
OSM_META = "pinmap-mcp/osm"

# Description of the whole server, which clients give to the model
INSTRUCTIONS = (
    "Shows places on an interactive map in the chat. This server does not search for places: "
    "get the coordinates from another tool or from the user, then call show_map. "
    f"One map holds places within {MAX_DISTANCE_KM} km of each other. If they may be farther apart, "
    "call check_map_fit first, then call show_map once for each group. "
    "Do not write map code, map URLs or tile URLs yourself."
)

MAX_PLACES = 50
MAX_NAME = 100
MAX_NOTE = 300
# About 0.6 GB. Shows the names of towns and the main roads
DEFAULT_OSM_ZOOM = 8
# How long tiles stay without being used, with --osm-download on-demand
DEFAULT_CACHE_DAYS = 30


class Place(BaseModel):
    # check_place checks the ranges. Limits here would give the model errors that do not say how to fix them
    name: Annotated[str, Field(description="Name shown on the pin, in the user's language.")]
    lat: Annotated[
        float,
        Field(
            description="Latitude, -90 to 90. Example: 35.681236",
            json_schema_extra={"minimum": -90, "maximum": 90},
        ),
    ]
    lng: Annotated[
        float,
        Field(
            description="Longitude, -180 to 180. Example: 139.767125",
            json_schema_extra={"minimum": -180, "maximum": 180},
        ),
    ]
    note: Annotated[str, Field(description="Optional short plain text shown when the pin is clicked.")] = ""


def check_place(index: int, place: Place) -> dict[str, str | float]:
    """Check one place and make it ready for the view. Errors tell the model how to fix them."""
    name = place.name.strip()
    label = f"places[{index}]"
    if not name:
        raise ToolError(f"{label}: name is empty.")
    if not (math.isfinite(place.lat) and math.isfinite(place.lng)):
        raise ToolError(f"{label}: lat and lng must be numbers.")
    if abs(place.lat) > 90:
        hint = " You probably swapped lat and lng." if abs(place.lng) <= 90 and abs(place.lat) <= 180 else ""
        raise ToolError(f"{label}: lat must be between -90 and 90, but it is {place.lat}.{hint}")
    if abs(place.lng) > 180:
        raise ToolError(f"{label}: lng must be between -180 and 180, but it is {place.lng}.")
    if place.lat == 0 and place.lng == 0:
        raise ToolError(f"{label}: lat and lng are both 0. Look up the real coordinates first.")
    return {
        "name": name[:MAX_NAME],
        "lat": place.lat,
        "lng": place.lng,
        "note": place.note.strip()[:MAX_NOTE],
    }


def load_html() -> str:
    """Build one HTML page with the libraries inside, so that the view loads no external code."""
    package = files("pinmap_mcp")
    vendor = package / "vendor"
    html = (package / "map.html").read_text(encoding="utf-8")
    for marker, name in (
        ("/*__LEAFLET_CSS__*/", "leaflet/leaflet.css"),
        ("/*__LEAFLET_JS__*/", "leaflet/leaflet.js"),
        ("/*__PROTOMAPS_JS__*/", "protomaps-leaflet/protomaps-leaflet.js"),
    ):
        if html.count(marker) != 1:
            raise RuntimeError(f"map.html must contain {marker} exactly once")
        html = html.replace(marker, (vendor / name).read_text(encoding="utf-8"))
    return html


def check_places(places: list[Place]) -> list[dict[str, str | float]]:
    if not 1 <= len(places) <= MAX_PLACES:
        raise ToolError(f"places must have 1 to {MAX_PLACES} items, but it has {len(places)}.")
    return [check_place(index, place) for index, place in enumerate(places)]


def group_places(places: list[dict[str, str | float]]) -> list[list[dict[str, str | float]]]:
    """Split places into groups that each fit on one map."""
    groups = group_nearby([(place["lat"], place["lng"]) for place in places])
    return [[places[index] for index in group] for group in groups]


def explain_groups(groups: list[list[dict[str, str | float]]]) -> str:
    listed = " ".join(
        f"Map {number}: {', '.join(str(place['name']) for place in group)}."
        for number, group in enumerate(groups, 1)
    )
    return f"Call show_map {len(groups)} times, once for each map, with only its places. {listed}"


def osm_map(
    store: Store | None, detail: Detail, places: list[dict[str, str | float]], japan: bool
) -> dict | None:
    """OpenStreetMap data for the view, or None if the GSI map is enough. japan: also use it in Japan."""
    points = [(place["lat"], place["lng"]) for place in places]
    if store is None or (not japan and all(in_japan(*point) for point in points)):
        return None
    try:
        archive = store.archive()
        if archive is None:
            # Until the download ends, the view shows the GSI map and the progress
            return {"progress": store.progress()}
        return cut_out(archive, unwrap(points), detail, japan)
    except (OSError, EOFError, FormatError) as error:
        logger.warning("Cannot read the OpenStreetMap data: %s", error)
        return None


def create_server(
    store: Store | None = None, detail: Detail = DETAILS["standard"], japan: bool = False
) -> MCPServer:
    """Without a store, places outside Japan are shown only on the rough GSI map.

    japan: draw Japan with OpenStreetMap too, instead of the GSI map.
    """
    apps = Apps()
    apps.add_html_resource(
        RESOURCE_URI,
        load_html(),
        name="map",
        title="Map",
        # There is no field for links. frame_domains allows the least: the view has no frames, while
        # resource_domains would allow scripts from these sites, and connect_domains requests to them
        csp=ResourceCsp(resource_domains=[TILE_ORIGIN], frame_domains=LINK_ORIGINS),
        prefers_border=False,
    )

    @apps.tool(
        resource_uri=RESOURCE_URI,
        title="Show map",
        description=(
            "Show one or more places as numbered pins on an interactive map in the chat. "
            "Get exact coordinates from a place search tool first. Do not guess them. "
            f"All places must be within {MAX_DISTANCE_KM} km of each other. "
            "For places farther apart, such as two cities, call this once for each area."
        ),
        annotations=ToolAnnotations(read_only_hint=True, open_world_hint=False),
    )
    def show_map(
        places: Annotated[
            list[Place],
            Field(
                description="Places to show, in order.",
                json_schema_extra={"minItems": 1, "maxItems": MAX_PLACES},
            ),
        ],
        connect: Annotated[
            bool,
            Field(description="true draws straight lines between the places in order. Not real routes."),
        ] = False,
    ) -> CallToolResult:
        checked = check_places(places)
        groups = group_places(checked)
        if len(groups) > 1:
            return CallToolResult(
                content=[
                    TextContent(
                        type="text",
                        text=f"No map was shown. These places are more than {MAX_DISTANCE_KM} km apart. "
                        + explain_groups(groups),
                    )
                ],
                # The view tells the user, in the language of the browser
                structured_content={"split": True},
                is_error=True,
            )
        osm = osm_map(store, detail, checked, japan)
        names = ", ".join(f"{number}. {place['name']}" for number, place in enumerate(checked, 1))
        return CallToolResult(
            content=[
                TextContent(
                    type="text",
                    text=f"The user now sees a map with these pins: {names}. "
                    "Do not write URLs or coordinates again.",
                )
            ],
            structured_content={"places": checked, "connect": connect},
            _meta={OSM_META: osm} if osm else None,
        )

    server = MCPServer(
        "pinmap-mcp",
        title="Pinmap",
        description="Shows places on an interactive map in the chat",
        instructions=INSTRUCTIONS,
        version=version("pinmap-mcp"),
        extensions=[apps],
    )

    @server.tool(
        title="Check map fit",
        description=(
            "Check whether places fit on one map, before calling show_map. It shows nothing to the user. "
            "It returns how to split the places into maps. Not needed for one place or one city."
        ),
        annotations=ToolAnnotations(read_only_hint=True, open_world_hint=False),
    )
    def check_map_fit(
        places: Annotated[
            list[Place],
            Field(
                description="Places to check. note is not needed.",
                json_schema_extra={"minItems": 1, "maxItems": MAX_PLACES},
            ),
        ],
    ) -> CallToolResult:
        groups = group_places(check_places(places))
        fits = len(groups) == 1
        text = "Yes, one map. Call show_map once with all the places." if fits else explain_groups(groups)
        return CallToolResult(
            content=[TextContent(type="text", text=text if fits else f"No, they are too far apart. {text}")],
            structured_content={
                "fits": fits,
                "maps": [[place["name"] for place in group] for group in groups],
            },
        )

    return server


def main() -> None:
    parser = argparse.ArgumentParser(prog="pinmap-mcp", description="MCP server that shows places on a map")
    parser.add_argument("--version", action="version", version=f"%(prog)s {version('pinmap-mcp')}")
    parser.add_argument("--transport", choices=["stdio", "streamable-http"], default="stdio")
    # There is no authentication, so only this computer can connect by default
    parser.add_argument("--host", default="127.0.0.1", help="streamable-http only (default: %(default)s)")
    parser.add_argument("--port", type=int, default=8000, help="streamable-http only (default: %(default)s)")
    parser.add_argument(
        "--config",
        type=Path,
        help=f"TOML file (default: the first of {', '.join(map(str, config.candidates()))})",
    )
    parser.add_argument(
        "--japan-map",
        choices=["gsi", "osm"],
        default="gsi",
        help="map of Japan. gsi: from the Geospatial Information Authority of Japan. "
        "osm: OpenStreetMap, which needs --osm-zoom 14 for the same streets (default: %(default)s)",
    )
    osm = parser.add_argument_group(
        "OpenStreetMap data (places outside Japan, and Japan with --japan-map osm)"
    )
    osm.add_argument(
        "--osm-zoom",
        type=int,
        choices=range(MAX_ZOOM + 1),
        metavar=f"0-{MAX_ZOOM}",
        help="deepest zoom level to download: 8 is 0.6 GB, 10 is 4 GB, 12 is 18 GB, 14 is 70 GB. "
        f"0 turns the data off (default: {DEFAULT_OSM_ZOOM}, or {MAX_ZOOM} with --osm-download on-demand)",
    )
    osm.add_argument(
        "--osm-dir",
        type=Path,
        default=default_directory(),
        help="where the data is kept (default: %(default)s)",
    )
    osm.add_argument(
        "--osm-download",
        choices=["auto", "on-demand", "never", "only"],
        default="auto",
        help="auto: download the whole world in the background when the server starts. "
        "on-demand: download only the maps that are shown, and keep them for --osm-cache-days. "
        "never: use only existing data. only: download and exit, without a server (default: %(default)s)",
    )
    osm.add_argument(
        "--osm-cache-days",
        type=positive,
        default=DEFAULT_CACHE_DAYS,
        metavar="DAYS",
        help="with --osm-download on-demand, delete map tiles that were not used for this many days. "
        "Every use starts the time again (default: %(default)s)",
    )
    osm.add_argument(
        "--osm-gc",
        action="store_true",
        help="delete the unused map tiles now and exit. With on-demand, the server also does this every day",
    )
    osm.add_argument(
        "--osm-detail",
        choices=list(DETAILS),
        default="standard",
        help="how much map data is put in one map (default: %(default)s)",
    )
    args = parser.parse_args()
    if path := args.config or config.find():
        try:
            # Later arguments win, so the command line comes after the file
            args = parser.parse_args(config.to_arguments(path) + sys.argv[1:])
        except config.ConfigError as error:
            parser.error(str(error))

    on_demand = args.osm_download == "on-demand"
    if args.osm_zoom is None:
        args.osm_zoom = MAX_ZOOM if on_demand else DEFAULT_OSM_ZOOM
    cache = TileCache(args.osm_dir / "tiles", args.osm_zoom, args.osm_cache_days)
    if args.osm_gc:
        count, size = cache.collect_garbage()
        print(f"Deleted {count} unused map tiles ({size / 10**6:.1f} MB)")
        return
    store = Store(args.osm_dir, cache if on_demand else None) if args.osm_zoom else None
    if store is None and args.japan_map == "osm":
        parser.error("--japan-map osm needs --osm-zoom 1 or more")
    if args.osm_download == "only":
        if store is None:
            parser.error("--osm-download only needs --osm-zoom 1 or more")
        logging.basicConfig(level=logging.INFO, format="%(message)s")
        sys.exit(0 if download(store, args.osm_zoom) else 1)

    server = create_server(store, DETAILS[args.osm_detail], args.japan_map == "osm")
    if store and args.osm_download == "auto":
        # It stops with the server. The next start continues the download
        threading.Thread(target=download, args=(store, args.osm_zoom), daemon=True).start()
    if store and on_demand:
        threading.Thread(target=cache.collect_garbage_daily, daemon=True).start()
    if args.transport == "stdio":
        server.run("stdio")
    elif listener := systemd_socket():
        run_on_socket(server, listener)
    else:
        server.run("streamable-http", host=args.host, port=args.port)


def positive(text: str) -> int:
    value = int(text)
    if value < 1:
        raise argparse.ArgumentTypeError("must be 1 or more")
    return value


def systemd_socket() -> socket.socket | None:
    """The socket from systemd socket activation, if there is one (see sd_listen_fds(3))."""
    if os.environ.get("LISTEN_PID") != str(os.getpid()) or os.environ.get("LISTEN_FDS") != "1":
        return None
    return socket.socket(fileno=3)


def run_on_socket(server: MCPServer, listener: socket.socket) -> None:
    import uvicorn

    # The address decides whether the Host header is checked, as with --host
    local = listener.family not in (socket.AF_INET, socket.AF_INET6)
    host = "127.0.0.1" if local else listener.getsockname()[0]
    uvicorn.Server(uvicorn.Config(server.streamable_http_app(host=host))).run(sockets=[listener])


def download(store: Store, zoom: int) -> bool:
    try:
        store.download(zoom)
        return True
    except (DownloadError, OSError) as error:
        logger.error("Cannot download the OpenStreetMap data: %s", error)
        return False


if __name__ == "__main__":
    main()
