releasesFor:
{
  pkgs,
  module,
  servicePkgs ? pkgs,
  service ? null,
}:
let
  test = import ./tests { inherit pkgs module; };
  releases = lib.filterAttrs (name: _: service == null || service == name) (releasesFor servicePkgs);
  inherit (pkgs) lib;

  testsFor =
    name: versions:
    builtins.listToAttrs (
      map (apiVersion: {
        name = "${name}-v${toString apiVersion}";
        value = test name {
          inherit apiVersion;
          schemaFile = versions.schemaFile apiVersion;
        };
      }) versions.testedApis
    );
in
{
  servarr-options = pkgs.callPackage ./tests/options.nix { inherit module; };
  servarr-versions = pkgs.callPackage ./tests/versions.nix { inherit releases; };
}
// pkgs.lib.optionalAttrs pkgs.stdenv.hostPlatform.isLinux (
  lib.concatMapAttrs testsFor releases
  // lib.optionalAttrs (releases ? radarr) {
    radarr-periodic = import ./tests/periodic.nix { inherit pkgs module; };
  }
)
