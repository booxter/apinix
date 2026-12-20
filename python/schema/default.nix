{ callPackage, python3 }:
let
  buildApplication = callPackage ../../nix/python-application.nix { };
in
buildApplication {
  name = "apinix-schema";
  root = ./.;
  localNetworking = true;
  dependencies = [
    python3.pkgs.openapi-pydantic
    python3.pkgs.pydantic
  ];
}
