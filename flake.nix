{
  description = "MCP server that shows places on an interactive map inside the chat";

  inputs.nixpkgs.url = "github:NixOS/nixpkgs/nixos-26.11";

  outputs = { self, nixpkgs }:
    let
      forAllSystems = nixpkgs.lib.genAttrs [ "x86_64-linux" "aarch64-linux" ];
    in
    {
      packages = forAllSystems (system: {
        default = nixpkgs.legacyPackages.${system}.callPackage ./package.nix { };
      });
      # services.pinmap-mcp for NixOS
      nixosModules.default = import ./nixos-module.nix { inherit self; };

      # "nix flake check" builds the package, runs the tests that need no browser, and tests the module in VMs
      checks = forAllSystems (system: {
        inherit (self.packages.${system}) default;
        nixos-module = nixpkgs.legacyPackages.${system}.testers.runNixOSTest (import ./tests/nixos.nix { inherit self; });
      });
    };
}
