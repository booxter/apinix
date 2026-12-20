let
  applications = import ./applications.nix;
  releases =
    pkgs:
    let
      versions = pkgs.callPackage ../../lib/versions.nix { };
    in
    builtins.mapAttrs (
      name: policy:
      versions (
        policy
        // {
          directory = ./schemas + "/${name}";
          packageVersion = pkgs.${name}.version;
        }
      )
    ) applications;
in
{
  module = { lib, ... }: {
    imports = lib.mapAttrsToList (import ./module.nix) applications;
  };

  schemas =
    pkgs:
    let
      generate = pkgs.callPackage ./schema.nix { };
    in
    builtins.mapAttrs (name: _: {
      package = generate name;
      directory = "services/servarr/schemas/${name}";
    }) applications;

  inherit releases;
  examples = ./docs/examples;
  checks = import ./checks.nix releases;
}
