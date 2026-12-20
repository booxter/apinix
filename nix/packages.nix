{ catalog, module }:
pkgs:
let
  inherit (pkgs) lib;
  # Discovery runs the actual NixOS binaries, also when updating from macOS.
  discoveryPkgs =
    if pkgs.stdenv.hostPlatform.isDarwin then import pkgs.path { system = "x86_64-linux"; } else pkgs;
  schemas = lib.concatMapAttrs (_: family: family.schemas pkgs discoveryPkgs) catalog.all;
  docs = import ./docs.nix {
    inherit pkgs module;
    services = catalog.configured;
  };
  generated = lib.concatMapAttrs (
    name: schema:
    {
      "${name}-upstream" = schema.upstream.package;
    }
    // lib.optionalAttrs (schema ? translate) {
      "${name}-schema" = schema.package;
    }
  ) schemas;
  updater = import ./update-schemas.nix { inherit pkgs schemas; };
in
{
  inherit schemas;
  packages = generated // {
    inherit docs;
    docs-serve = pkgs.writeShellApplication {
      name = "docs-serve";
      text = ''
        exec ${pkgs.python3}/bin/python -m http.server --bind 127.0.0.1 --directory ${docs} "$@"
      '';
    };
    apinix = (pkgs.callPackage ../python { }).runtime;
    update-upstream = updater "update-upstream";
    update-schemas = updater "update-schemas";
    update = updater "update";
  };
}
