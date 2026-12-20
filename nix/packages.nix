{ services, module }:
pkgs:
let
  inherit (pkgs) lib;
  schemas = lib.concatMapAttrs (_: family: family.schemas pkgs) services;
  docs = import ./docs.nix { inherit pkgs services module; };
  generated = lib.mapAttrs' (name: schema: lib.nameValuePair "${name}-schema" schema.package) schemas;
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
    apinix = pkgs.callPackage ../runtime { };
    update-schemas = import ./update-schemas.nix { inherit pkgs schemas; };
  };
}
