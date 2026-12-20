pkgs:
let
  radarr-schema = pkgs.callPackage ./services/servarr/schema.nix { };
in
{
  inherit radarr-schema;
  apinix = pkgs.callPackage ./runtime { };
  update-schemas = pkgs.writeShellApplication {
    name = "update-schemas";
    runtimeInputs = [ pkgs.coreutils ];
    text = ''
      install -m644 ${radarr-schema} services/servarr/schemas/radarr.json
    '';
  };
}
