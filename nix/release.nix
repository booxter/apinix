{ tag }:
let
  flake = builtins.getFlake (toString ../.);
  pkgs = flake.inputs.nixpkgs.legacyPackages.x86_64-linux;
  inherit (pkgs) lib;

  # Keep the image tag and Python version identical after PEP 440 normalization.
  number = "(0|[1-9][0-9]*)";
  valid = builtins.match "v${number}[.]${number}[.]${number}((a|b|rc)${number})?" tag != null;
  python = pkgs.callPackage ../python { releaseVersion = lib.removePrefix "v" tag; };
  packages = {
    apinix = python.runtime;
    inherit (python) wheels;
    image = import ./image.nix { inherit pkgs python; };
  };
  checks = import ../python/checks.nix {
    inherit pkgs python;
    services = (import ../services).configured;
  };
in
assert lib.assertMsg valid "Expected a release tag like v1.2.3 or v1.2.3rc1";
pkgs.linkFarm "apinix-release-${python.version}" {
  inherit (packages) image wheels;
  "checks/runtime" = checks.runtime-coverage;
  "checks/wheels" = import ./tests/wheels.nix { inherit pkgs packages; };
  "checks/image" = import ./tests/image.nix { inherit pkgs packages; };
}
