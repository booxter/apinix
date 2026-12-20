{ callPackage, python3 }:
let
  buildApplication = callPackage ../nix/python-application.nix { };
in
buildApplication {
  name = "apinix-schema";
  root = ./.;
  dependencies = [ python3.pkgs.openapi-pydantic ];
}
