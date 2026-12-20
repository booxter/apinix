pkgs:
let
  inherit (pkgs) lib;
  generate = pkgs.callPackage ../services/servarr/schema.nix { };
  schemas = lib.genAttrs (builtins.attrNames (import ../services/servarr/applications.nix)) generate;
in
lib.mapAttrs' (name: schema: lib.nameValuePair "${name}-schema" schema) schemas
// {
  apinix = pkgs.callPackage ../runtime { };
  update-schemas = pkgs.writeShellApplication {
    name = "update-schemas";
    runtimeInputs = [ pkgs.rsync ];
    text = lib.concatLines (
      lib.mapAttrsToList (name: schema: ''
        rsync -rcp --chmod=u+w --delete \
          --include='*/' --include='v[0-9]*.json' --exclude='*' \
          ${schema}/ services/servarr/schemas/${name}/
      '') schemas
    );
  };
}
