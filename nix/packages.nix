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
  docs = import ./docs.nix {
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
  inventory = import ./compatibility.nix {
    inherit lib schemas;
    services = catalog.configured;
    inherit (import ./release-pins.nix { inherit pkgs; }) pins;
  };
  python = pkgs.callPackage ../python { };
  updater = import ./update-command.nix { inherit pkgs; };
in
{
  inherit schemas;
  packages =
    generated
    // (import ./release-commands.nix {
      inherit pkgs;
      add = updater "add-release";
    })
    // {
      inherit docs;
      list-compatibility = pkgs.writeShellApplication {
        name = "list-compatibility";
        text = ''printf "%s\\n" ${lib.escapeShellArg inventory.report}'';
      };
      docs-serve = pkgs.writeShellApplication {
        name = "docs-serve";
        text = ''
          exec ${pkgs.python3}/bin/python -m http.server --bind 127.0.0.1 --directory ${docs} "$@"
        '';
      };
      apinix = python.runtime;
      inherit (python) wheels;
      update-upstream = updater "update-upstream";
      update-schemas = updater "update-schemas";
      update = updater "update";
      add-release = updater "add-release";
    }
    // lib.optionalAttrs pkgs.stdenv.hostPlatform.isLinux {
      image = import ./image.nix { inherit pkgs python; };
    };
}
