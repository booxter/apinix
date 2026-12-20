applications:
{ pkgs, module }:
let
  test = import ./tests { inherit pkgs module; };
  versionsFor = pkgs.callPackage ../../lib/versions.nix { };
  releases = builtins.mapAttrs (
    name: policy:
    versionsFor (
      policy
      // {
        directory = ./schemas + "/${name}";
        packageVersion = pkgs.${name}.version;
      }
    )
  ) applications;

  testsFor =
    name: versions:
    builtins.listToAttrs (
      map (apiVersion: {
        name = "${name}-v${toString apiVersion}";
        value = test name {
          inherit apiVersion;
          schemaFile = versions.schemaFile apiVersion;
        };
      }) versions.tested
    );
in
{
  servarr-options = pkgs.callPackage ./tests/options.nix { };
  servarr-versions = pkgs.callPackage ./tests/versions.nix { inherit releases; };
}
// pkgs.lib.optionalAttrs pkgs.stdenv.hostPlatform.isLinux (
  pkgs.lib.concatMapAttrs testsFor releases
)
