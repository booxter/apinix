{ services, module }:
pkgs:
let
  inherit (pkgs) lib;
  schemas = lib.concatMapAttrs (_: family: family.schemas pkgs) services;
  generated = lib.mapAttrs' (name: schema: lib.nameValuePair "${name}-schema" schema.package) schemas;
in
{
  inherit schemas;
  packages = generated // {
    docs = import ./docs.nix { inherit pkgs services module; };
    apinix = pkgs.callPackage ../runtime { };
    update-schemas = import ./update-schemas.nix { inherit pkgs schemas; };
  };
}
