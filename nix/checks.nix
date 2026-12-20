{
  pkgs,
  packages,
  module,
  lint,
}:
let
  applications = import ../services/servarr/applications.nix;
  test = import ../services/servarr/tests { inherit pkgs module; };
  testsFor =
    name: policy:
    let
      versions = pkgs.callPackage ../lib/versions.nix { } (
        policy
        // {
          directory = ../services/servarr/schemas + "/${name}";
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

  checkSchema = name: ''
    diff -ru ${../services/servarr/schemas + "/${name}"} ${packages."${name}-schema"}
  '';
in
{
  inherit lint;
  runtime = packages.apinix;
  options = pkgs.callPackage ../lib/tests/options.nix { };
  versions = pkgs.callPackage ../lib/tests/versions.nix { };

  servarr-options = pkgs.callPackage ../services/servarr/tests/options.nix { };
  servarr-versions = pkgs.callPackage ../services/servarr/tests/versions.nix { };

  actions = pkgs.runCommand "check-actions-lock" { nativeBuildInputs = [ pkgs.gh-actions-lock ]; } ''
    cp -R ${../.github} .github
    GH_ACTIONS_LOCK_REPO_ROOT="$PWD" gh-actions-lock --verify-local
    touch "$out"
  '';

  schema = pkgs.runCommand "check-servarr-schemas" { } ''
    ${pkgs.lib.concatMapStringsSep "\n" checkSchema (builtins.attrNames applications)}
    touch "$out"
  '';
}
// pkgs.lib.optionalAttrs pkgs.stdenv.hostPlatform.isLinux (
  pkgs.lib.concatMapAttrs testsFor applications
)
