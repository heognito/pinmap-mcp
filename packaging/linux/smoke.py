"""Check an installed package. Run it with the Python inside the package:

<package>/python/bin/python3 -I smoke.py <command> [arguments]...
"""

import asyncio
import sys
import urllib.request

from mcp import Client
from mcp.client.stdio import StdioServerParameters, stdio_client


async def main() -> None:
    command, *arguments = sys.argv[1:]
    # Without a download
    server = StdioServerParameters(command=command, args=[*arguments, "--osm-zoom", "0"])
    async with Client(stdio_client(server)) as client:
        tools = {tool.name for tool in (await client.list_tools()).tools}
        assert tools == {"show_map", "check_map_fit"}, tools
        places = [{"name": "Tokyo", "lat": 35.68, "lng": 139.76}]
        result = await client.call_tool("show_map", {"places": places})
        assert not result.is_error, result
        page = await client.read_resource("ui://pinmap-mcp/map.html")
        assert "leaflet" in page.contents[0].text


asyncio.run(main())
# The certificates of the system are found
urllib.request.urlopen("https://github.com", timeout=30).close()
print("The package works")
