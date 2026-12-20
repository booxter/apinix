{ callPackage, python3 }:
let
  buildApplication = callPackage ../lib/python-application.nix { };
in
buildApplication {
  name = "apinix-schema";
  root = ./.;
  dependencies = [ python3.pkgs.openapi-pydantic ];
}
