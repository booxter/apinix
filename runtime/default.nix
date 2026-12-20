{ callPackage, python3 }:
let
  buildApplication = callPackage ../nix/python-application.nix { };
in
buildApplication {
  name = "apinix";
  root = ./.;
  dependencies = with python3.pkgs; [
    httpx
    jsonschema
  ];
  checkInputs = with python3.pkgs; [
    pytest-httpserver
    types-jsonschema
  ];
  checkEnv.JELLYFIN_SCHEMAS = "${../services/jellyfin/schemas/jellyfin}";
  localNetworking = true;
}
