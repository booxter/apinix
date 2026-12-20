{
  pkgs,
  packages,
  module,
  lint,
}:
let
  applications = import ./services/servarr/applications.nix;
  test =
    name: policy:
    let
      versions = pkgs.callPackage ./lib/versions.nix { } (
        policy
        // {
          directory = ./services/servarr/schemas + "/${name}";
          packageVersion = pkgs.${name}.version;
        }
      );
    in
    import ./services/servarr/tests { inherit pkgs module; } name { apiVersion = versions.default; };
  checkSchema = name: ''
    diff -ru ${./services/servarr/schemas + "/${name}"} ${packages."${name}-schema"}
  '';
in
{
  inherit lint;
  runtime = packages.apinix;
  options = pkgs.callPackage ./lib/test-options.nix { };
  versions = pkgs.callPackage ./lib/test-versions.nix { };

  actions = pkgs.runCommand "check-actions-lock" { nativeBuildInputs = [ pkgs.gh-actions-lock ]; } ''
    cp -R ${./.github} .github
    GH_ACTIONS_LOCK_REPO_ROOT="$PWD" gh-actions-lock --verify-local
    touch "$out"
  '';

  schema = pkgs.runCommand "check-servarr-schemas" { } ''
    ${pkgs.lib.concatMapStringsSep "\n" checkSchema (builtins.attrNames applications)}
    touch "$out"
  '';
}
// pkgs.lib.optionalAttrs pkgs.stdenv.hostPlatform.isLinux (pkgs.lib.mapAttrs test applications)
