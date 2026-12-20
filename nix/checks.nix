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
  checkSchema = schema: ''
    diff -ru ${../. + "/${schema.directory}"} ${schema.package}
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
// familyChecks
