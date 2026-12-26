let
  applications = import ./applications.nix;
  registry = import ../../nix/releases/registry.nix {
    family = "servarr";
    inherit applications;
    discover = pkgs: servicePkgs: pkgs.callPackage ./discovery.nix { inherit servicePkgs; };
  };
in
{
  inherit (registry) releases schemas;
  compatibility.swagger-cli = ./discovery/swagger;
  docs = ./docs;
  python = {
    root = ./python;
    checkEnv.SERVARR_UPSTREAM = "${./upstream}";
    checkEnv.SERVARR_SCHEMAS = "${./schemas}";
  };
  module = { lib, ... }: {
    imports = lib.mapAttrsToList (import ./module.nix) applications;
  };

  checks = import ./checks.nix registry.releases;
}
