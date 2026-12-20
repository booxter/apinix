{
  pkgs,
  packages,
  module,
  lint,
}:
{
  inherit lint;
  runtime = packages.apinix;
  options = pkgs.callPackage ./lib/test-options.nix { };

  actions = pkgs.runCommand "check-actions-lock" { nativeBuildInputs = [ pkgs.gh-actions-lock ]; } ''
    cp -R ${./.github} .github
    GH_ACTIONS_LOCK_REPO_ROOT="$PWD" gh-actions-lock --verify-local
    touch "$out"
  '';

  schema = pkgs.runCommand "check-radarr-schema" { } ''
    diff -u ${./services/servarr/schemas/radarr.json} ${packages.radarr-schema}
    touch "$out"
  '';
}
// pkgs.lib.optionalAttrs pkgs.stdenv.hostPlatform.isLinux {
  radarr = import ./services/servarr/tests { inherit pkgs module; };
}
