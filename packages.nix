pkgs:
let
  radarr-schema = pkgs.callPackage ./services/radarr/schema.nix { };
in
{
  inherit radarr-schema;
  apinix = pkgs.callPackage ./runtime { };
  update-schemas = pkgs.writeShellApplication {
    name = "update-schemas";
    runtimeInputs = [ pkgs.coreutils ];
    text = ''
      install -m644 ${radarr-schema} services/radarr/schema.json
    '';
  };
}
