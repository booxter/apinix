{ catalog, module }:
pkgs:
let
  inherit (pkgs) lib;
  # Discovery runs the actual NixOS binaries, also when updating from macOS.
  discoveryPkgs =
    if pkgs.stdenv.hostPlatform.isDarwin then import pkgs.path { system = "x86_64-linux"; } else pkgs;
  schemas = lib.concatMapAttrs (_: family: family.schemas pkgs discoveryPkgs) catalog.all;
  apis = lib.mapAttrs (
    name: schema:
    let
      source = ../. + "/${schema.upstream.directory}/${pkgs.${name}.version}";
    in
    {
      inherit source;
      discovered = schema ? openapi;
      original = schema.upstream.openapi or true;
      package =
        if schema ? openapi then
          schema.openapi source
        else
          pkgs.runCommand "${name}-openapi" { } ''
            cd ${source}
            shopt -s globstar failglob
            mkdir -p "$out"
            cp --parents **/openapi.json "$out"
          '';
    }
  ) schemas;
  docs = import ./docs.nix {
    inherit pkgs module apis;
    services = catalog.configured;
  };
  generated = lib.concatMapAttrs (
    name: schema:
    {
      "${name}-upstream" = schema.upstream.package;
      "${name}-openapi" = apis.${name}.package;
    }
    // lib.optionalAttrs (schema ? translate) {
      "${name}-schema" = schema.package;
    }
  ) schemas;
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
      add-release = updater "add-release";
    };
}
