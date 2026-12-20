let
  applications = import ./applications.nix;
  registry = import ../../lib/releases.nix {
    family = "servarr";
    inherit applications;
    discover = pkgs: pkgs.callPackage ./discovery.nix { };
  };
in
{
  inherit (registry) releases schemas;
  docs = ./docs;
  python.root = ./python;
  module = { lib, ... }: {
    imports = lib.mapAttrsToList (import ./module.nix) applications;
  };

  checks = import ./checks.nix registry.releases;
}
