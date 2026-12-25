{
  pkgs,
  releaseVersion ? null,
}:
let
  python = pkgs.callPackage ../../python (
    pkgs.lib.optionalAttrs (releaseVersion != null) { inherit releaseVersion; }
  );
in
{
  inherit python;
  packages = {
    apinix = python.runtime;
    inherit (python) wheels;
  }
  // pkgs.lib.optionalAttrs pkgs.stdenv.hostPlatform.isLinux {
    image = import ./image.nix { inherit pkgs python; };
  };
}
