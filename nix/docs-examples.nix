{
  pkgs,
  module,
  services,
}:
let
  inherit (pkgs) lib;
  evaluate =
    examples:
    (import (pkgs.path + "/nixos/lib/eval-config.nix") {
      system = "x86_64-linux";
      modules = [ module ] ++ examples;
    }).config;

  checkFamily =
    family:
    let
      directory = family.docs + "/examples";
      examples = lib.filter (lib.hasSuffix ".nix") (lib.filesystem.listFilesRecursive directory);
      releases = family.releases pkgs;

      # Each quick start must work alone. The guide modules add settings
      # to those examples, so evaluate the complete configuration as well.
      checkService =
        name:
        let
          config = evaluate [ (directory + "/${name}.nix") ];
          cfg = config.apinix.${name};
        in
        config.services.${name}.enable && cfg.enable && builtins.deepSeq cfg true;
      alternatives = lib.partition (path: baseNameOf path == "provision.nix") examples;
      combined = evaluate alternatives.wrong;
      standalone =
        example: builtins.deepSeq (builtins.intersectAttrs releases (evaluate [ example ]).apinix) true;
    in
    builtins.all checkService (builtins.attrNames releases)
    && builtins.all standalone alternatives.right
    && builtins.deepSeq (builtins.intersectAttrs releases combined.apinix) true;
in
assert builtins.all checkFamily (builtins.attrValues services);
pkgs.runCommand "check-docs-examples" { } "touch $out"
