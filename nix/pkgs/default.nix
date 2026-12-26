{ catalog, module }:
pkgs:
let
  inherit (pkgs) lib;
  # Discovery runs the actual NixOS binaries, also when updating from macOS.
  discoveryPkgs =
    if pkgs.stdenv.hostPlatform.isDarwin then import pkgs.path { system = "x86_64-linux"; } else pkgs;
  schemas = lib.concatMapAttrs (_: family: family.schemas pkgs discoveryPkgs) catalog.all;
  openapi = import ./openapi.nix { inherit pkgs; };
  apis = lib.mapAttrs (_: openapi) schemas;
  docs = import ../docs {
    inherit pkgs module apis;
    services = catalog.configured;
  };
  generated = lib.concatMapAttrs (
    name: schema:
    {
      "${name}-upstream" = schema.upstream.package;
      "${name}-openapi" = apis.${name}.releases.${schema.packageVersion}.package;
    }
    // lib.optionalAttrs (schema ? translate) {
      "${name}-schema" = schema.package;
    }
  ) schemas;
  inherit (import ../releases/pins.nix { inherit pkgs; }) pins;
  inventory = import ../releases/compatibility.nix {
    inherit lib schemas pins;
    services = catalog.configured;
  };
in
{
  inherit
    schemas
    apis
    inventory
    pins
    ;
  packages =
    generated
    // (import ./artifacts.nix { inherit pkgs; }).packages
    // (import ../releases/commands.nix { inherit pkgs inventory; })
    // {
      inherit docs;
      docs-serve = pkgs.writeShellApplication {
        name = "docs-serve";
        text = ''
          exec ${lib.getExe' pkgs.python3 "python"} -m http.server --bind 127.0.0.1 --directory ${docs} "$@"
        '';
      };
    };
}
