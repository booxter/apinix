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
          cfg = config.services.${name}.apinix;
        in
        config.services.${name}.enable && cfg.enable && builtins.deepSeq cfg true;
      alternatives = family.standaloneExamples or [ ];
      checkExamples =
        files:
        let
          config = evaluate files;
        in
        builtins.all (name: builtins.deepSeq config.services.${name}.apinix true) (
          builtins.attrNames releases
        );
    in
    builtins.all checkService (builtins.attrNames releases)
    && builtins.all (example: checkExamples [ example ]) alternatives
    && checkExamples (lib.subtractLists alternatives examples);
in
assert builtins.all checkFamily (builtins.attrValues services);
pkgs.runCommand "check-docs-examples" { } "touch $out"
