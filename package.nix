# Package definition. The version comes from pyproject.toml
{ lib, python3Packages }:

python3Packages.buildPythonApplication (finalAttrs: {
  pname = "pinmap-mcp";
  inherit ((lib.importTOML ./pyproject.toml).project) version;
  pyproject = true;

  # Changes to other files, such as documents, do not cause a rebuild
  src = lib.fileset.toSource {
    root = ./.;
    fileset = lib.fileset.unions [
      ./pyproject.toml
      ./README.md
      ./LICENSE
      ./THIRD_PARTY_NOTICES.md
      ./packaging/config.toml
      ./src
      (lib.fileset.difference ./tests ./tests/nixos.nix)
    ];
  };

  build-system = [ python3Packages.uv-build ];
  dependencies = [ python3Packages.mcp ];

  # Tests of the view need Chromium, so they are skipped
  nativeCheckInputs = [ python3Packages.pytestCheckHook ];

  # Runs tests/fake_osm.py in tests/nixos.nix
  passthru.testPython = python3Packages.python.withPackages (_: [ (python3Packages.toPythonModule finalAttrs.finalPackage) ]);

  meta = {
    description = "MCP server that shows places on an interactive map inside the chat";
    license = with lib.licenses; [ mit bsd2 bsd3 isc ];
    mainProgram = "pinmap-mcp";
  };
})
