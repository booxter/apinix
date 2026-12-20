releasesFor:
{ pkgs, module }:
let
  test = import ./tests { inherit pkgs module; };
  releases = releasesFor pkgs;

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
  servarr-options = pkgs.callPackage ./tests/options.nix { inherit module; };
  servarr-versions = pkgs.callPackage ./tests/versions.nix { inherit releases; };
}
// pkgs.lib.optionalAttrs pkgs.stdenv.hostPlatform.isLinux (
  pkgs.lib.concatMapAttrs testsFor releases
)
