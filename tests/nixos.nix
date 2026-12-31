# VM test of nixos-module.nix: one machine always runs the server, the other starts it on demand
# Run: nix build -L .#checks.x86_64-linux.nixos-module
{ self }:
{ pkgs, ... }:

let
  # Fake map data up to zoom 5, because the machines have no internet access
  data = pkgs.runCommand "fake-osm" { nativeBuildInputs = [ self.packages.${pkgs.stdenv.hostPlatform.system}.default.passthru.testPython ]; } ''
    cp ${../tests/fake_osm.py} fake_osm.py
    python -c 'import fake_osm, sys; open(sys.argv[1], "wb").write(fake_osm.make_archive())' $out
  '';
  machine = {
    imports = [ self.nixosModules.default ];
    services.pinmap-mcp = {
      enable = true;
      port = 20112;
      osm.zoom = 5;
    };
  };
in
{
  name = "pinmap-mcp-module";

  nodes.always = machine;
  nodes.ondemand = {
    imports = [ machine ];
    services.pinmap-mcp = {
      socketActivation = true;
      japanMap = "osm";
    };
  };

  testScript = ''
    import json

    url = "http://127.0.0.1:20112/mcp"
    paris = {"places": [{"name": "Paris", "lat": 48.85, "lng": 2.35}]}
    tokyo = {"places": [{"name": "Tokyo", "lat": 35.68, "lng": 139.76}]}

    def call(machine, method, params, session=None):
        body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params})
        headers = "-H 'Content-Type: application/json' -H 'Accept: application/json, text/event-stream'"
        if session:
            headers += f" -H 'Mcp-Session-Id: {session}' -H 'MCP-Protocol-Version: 2025-06-18'"
        return machine.succeed(f"curl -sS --max-time 60 -i {headers} -d '{body}' {url}")

    def show(machine, places=paris):
        out = call(machine, "initialize", {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "test", "version": "1"}})
        session = next(line.split(":", 1)[1].strip() for line in out.splitlines() if line.lower().startswith("mcp-session-id"))
        out = call(machine, "tools/call", {"name": "show_map", "arguments": places}, session)
        assert '"isError":true' not in out, out
        return out

    start_all()

    always.wait_for_unit("pinmap-mcp.service")
    always.wait_for_open_port(20112)

    # On demand: nothing runs until the first connection, which waits for the server
    ondemand.wait_for_unit("pinmap-mcp.socket")
    ondemand.fail("systemctl is-active pinmap-mcp.service")
    show(ondemand)
    ondemand.succeed("systemctl is-active pinmap-mcp.service")

    for machine in (always, ondemand):
        # Without data, the map still works and the view is told that data is on the way
        assert '"progress"' in show(machine)

        # The server finds new data without a restart. Both services use the same directory
        machine.succeed("cp ${data} /var/lib/pinmap-mcp/osm-20260101-z5.pmtiles")
        out = show(machine)
        assert '"tiles":{' in out, out[:3000]

        # The timer starts the download in the background. It ends at once when the data is there
        machine.succeed("systemctl is-active pinmap-mcp-download.timer")
        machine.succeed("systemctl restart pinmap-mcp-download.service")
        machine.succeed("ls /var/lib/pinmap-mcp/osm-20260101-z5.pmtiles")
        show(machine)

        # Only this computer can connect
        machine.succeed("ip addr add 1.2.3.4/32 dev lo")
        machine.fail("curl -sS --max-time 5 http://1.2.3.4:20112/mcp")

    # japanMap decides what Japan is drawn with
    assert '"tiles":{' not in show(always, tokyo)
    assert '"tiles":{' in show(ondemand, tokyo)
  '';
}
