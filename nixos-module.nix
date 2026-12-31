# NixOS module: runs the server over HTTP. See docs/usage.md
{ self }:
{ config, lib, pkgs, ... }:

let
  cfg = config.services.pinmap-mcp;
  inherit (lib) mkEnableOption mkIf mkMerge mkOption types;

  user = "pinmap-mcp";
  local = builtins.elem cfg.host [ "127.0.0.1" "::1" "localhost" ];
  # "localhost" is not an address, so sockets need a number
  socketHost = if cfg.host == "localhost" then "127.0.0.1" else cfg.host;
  socketAddress = if lib.hasInfix ":" socketHost then "[${socketHost}]" else socketHost;

  osmArguments = [ "--osm-zoom" (toString cfg.osm.zoom) ];
  # Every setting is an option here, so a file in /etc must not change anything
  command = arguments: lib.escapeShellArgs ([
    (lib.getExe cfg.package)
    "--config"
    (pkgs.writeText "pinmap-mcp.toml" "")
  ] ++ osmArguments ++ arguments);

  # Limits for both services. They share one temporary user, because they share the directory with the data
  hardening = {
    User = user;
    DynamicUser = true;
    StateDirectory = user;
    CapabilityBoundingSet = "";
    LockPersonality = true;
    MemoryDenyWriteExecute = true;
    PrivateDevices = true;
    ProtectClock = true;
    ProtectControlGroups = true;
    ProtectHome = true;
    ProtectHostname = true;
    ProtectKernelLogs = true;
    ProtectKernelModules = true;
    ProtectKernelTunables = true;
    ProtectProc = "invisible";
    RestrictAddressFamilies = [ "AF_INET" "AF_INET6" "AF_UNIX" ];
    RestrictNamespaces = true;
    RestrictRealtime = true;
    SystemCallArchitectures = "native";
    SystemCallFilter = [ "@system-service" ];
  };
  # The server itself never connects to the internet
  onlyLocal = mkIf local {
    IPAddressAllow = [ "localhost" ];
    IPAddressDeny = [ "any" ];
  };
in
{
  options.services.pinmap-mcp = {
    enable = mkEnableOption "pinmap-mcp, an MCP server that shows maps in AI chats";

    package = mkOption {
      type = types.package;
      default = self.packages.${pkgs.stdenv.hostPlatform.system}.default;
      defaultText = lib.literalExpression "pinmap-mcp.packages.\${system}.default";
      description = "The package to run.";
    };

    host = mkOption {
      type = types.str;
      default = "127.0.0.1";
      description = "Address to listen on. There is no authentication, so read SECURITY.md before you change it.";
    };

    port = mkOption {
      type = types.port;
      default = 8000;
      description = "Port to listen on. Clients connect to http://<host>:<port>/mcp.";
    };

    socketActivation = mkOption {
      type = types.bool;
      default = false;
      description = ''
        If true, systemd listens on the port and starts the server on the first connection.
        If false, the server always runs.
      '';
    };

    japanMap = mkOption {
      type = types.enum [ "gsi" "osm" ];
      default = "gsi";
      description = ''
        Map of Japan. "gsi" comes from the Geospatial Information Authority of Japan.
        "osm" is OpenStreetMap, as in other countries. It needs osm.zoom = 14 for the same streets.
      '';
    };

    osm = {
      zoom = mkOption {
        type = types.ints.between 0 15;
        default = 8;
        description = ''
          Deepest zoom level of the OpenStreetMap data, which is used outside Japan and with japanMap = "osm".
          8 is 0.6 GB, 10 is 4 GB, 12 is 18 GB and 14 is 70 GB. 0 turns the data off.
          It is kept in /var/lib/pinmap-mcp. A lower number does not make existing data smaller.
        '';
      };

      detail = mkOption {
        type = types.enum [ "performance" "standard" "quality" ];
        default = "standard";
        description = "How much map data is put in one map.";
      };
    };
  };

  config = mkIf cfg.enable (mkMerge [
    {
      assertions = [{
        assertion = cfg.japanMap != "osm" || cfg.osm.zoom > 0;
        message = "services.pinmap-mcp: japanMap = \"osm\" needs osm.zoom of 1 or more";
      }];

      systemd.services.pinmap-mcp = {
        description = "Map MCP server";
        wantedBy = mkIf (!cfg.socketActivation) [ "multi-user.target" ];
        serviceConfig = mkMerge [
          hardening
          onlyLocal
          {
            ExecStart = command [
              "--transport" "streamable-http"
              "--host" cfg.host
              "--port" (toString cfg.port)
              "--japan-map" cfg.japanMap
              "--osm-detail" cfg.osm.detail
              # pinmap-mcp-download does this, so that the server needs no internet access
              "--osm-download" "never"
            ];
            Restart = "on-failure";
            RestartSec = 10;
          }
        ];
      };
    }

    (mkIf cfg.socketActivation {
      systemd.sockets.pinmap-mcp = {
        description = "Socket of the map MCP server";
        wantedBy = [ "sockets.target" ];
        listenStreams = [ "${socketAddress}:${toString cfg.port}" ];
        socketConfig = onlyLocal;
      };
    })

    (mkIf (cfg.osm.zoom > 0) {
      # Download in the background after nixos-rebuild and after boot. A timer starts it, because
      # nixos-rebuild would otherwise wait for the end of the download
      systemd.timers.pinmap-mcp-download = {
        description = "Download map data for the map MCP server in the background";
        wantedBy = [ "timers.target" ];
        timerConfig.OnActiveSec = "5s";
        # Start it again when the zoom changes
        restartTriggers = osmArguments;
      };

      # Ends at once when the data is there. Progress: journalctl -fu pinmap-mcp-download
      systemd.services.pinmap-mcp-download = {
        description = "Download map data for the map MCP server";
        wants = [ "network-online.target" ];
        after = [ "network-online.target" ];
        # Try again later when the network fails for a long time
        startLimitIntervalSec = 0;
        serviceConfig = mkMerge [
          hardening
          {
            Type = "oneshot";
            TimeoutStartSec = "infinity";
            ExecStart = command [ "--osm-download" "only" ];
            Restart = "on-failure";
            RestartSec = "30min";
            # Must not slow down other services
            Nice = 10;
            IOSchedulingClass = "idle";
          }
        ];
      };
    })
  ]);
}
