let
  applications = import ./applications.nix;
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

  checks = import ./checks.nix applications;
}
