applications:
{ pkgs, module }:
let
  test = import ./tests { inherit pkgs module; };
  testsFor =
    name: policy:
    let
      versions = pkgs.callPackage ../../lib/versions.nix { } (
        policy
        // {
          directory = ./schemas + "/${name}";
          packageVersion = pkgs.${name}.version;
        }
      );
    in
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
  servarr-versions = pkgs.callPackage ./tests/versions.nix { };
}
// pkgs.lib.optionalAttrs pkgs.stdenv.hostPlatform.isLinux (
  pkgs.lib.concatMapAttrs testsFor applications
)
