pkgs:
let
  inherit (pkgs) lib;
  generate = pkgs.callPackage ./services/servarr/schema.nix { };
  schemas = lib.mapAttrs generate (import ./services/servarr/applications.nix);
in
lib.mapAttrs' (name: schema: lib.nameValuePair "${name}-schema" schema) schemas
// {
  apinix = pkgs.callPackage ./runtime { };
  update-schemas = pkgs.writeShellApplication {
    name = "update-schemas";
    runtimeInputs = [ pkgs.coreutils ];
    text = lib.concatLines (
      lib.mapAttrsToList (name: schema: ''
        install -m644 ${schema} services/servarr/schemas/${name}.json
      '') schemas
    );
  };
}
