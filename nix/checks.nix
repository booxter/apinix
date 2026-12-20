{
  pkgs,
  packages,
  services,
  schemas,
  module,
  lint,
}:
let
  familyChecks = pkgs.lib.concatMapAttrs (_: family: family.checks { inherit pkgs module; }) services;
  checkOptions = import ../lib/tests/schema.nix { inherit (pkgs) lib; };
  checkSchema =
    schema:
    let
      directory = ../. + "/${schema.directory}";
      # A distinct derivation forces a second discovery with fresh application state.
      repeat = schema.package.overrideAttrs (old: {
        name = "${old.name}-repeat";
      });
    in
    assert checkOptions directory;
    ''
      diff -ru ${directory} ${schema.package}
      diff -ru ${schema.package} ${repeat}
    '';
in
{
  inherit lint;
  runtime = packages.apinix;
  inherit (packages) docs;
  docs-examples = import ./docs-examples.nix { inherit pkgs module services; };
  options = pkgs.callPackage ../lib/tests/options.nix { };
  versions = pkgs.callPackage ../lib/tests/versions.nix { };

  actions = pkgs.runCommand "check-actions-lock" { nativeBuildInputs = [ pkgs.gh-actions-lock ]; } ''
    cp -R ${../.github} .github
    GH_ACTIONS_LOCK_REPO_ROOT="$PWD" gh-actions-lock --verify-local
    touch "$out"
  '';

  schema = pkgs.runCommand "check-schemas" { } ''
    ${pkgs.lib.concatMapStringsSep "\n" checkSchema (builtins.attrValues schemas)}
    touch "$out"
  '';
}
// (import ../python/checks.nix { inherit pkgs services; })
// familyChecks
