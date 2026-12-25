{ pkgs, services }:
let
  inherit (pkgs) lib;
  forFamilies = action: lib.concatMapStringsSep "\n" action (builtins.attrNames services);
  generated =
    pkgs.runCommand "generated-validation-cases"
      {
        nativeBuildInputs = [ pkgs.python3 ];
      }
      (
        forFamilies (family: ''
          python ${./.}/generate.py ${../../../services + "/${family}/schemas"} "$out/${family}"
        '')
      );
  cases =
    pkgs.runCommand "validation-cases"
      {
        nativeBuildInputs = [ pkgs.python3 ];
      }
      (
        forFamilies (family: ''
          python ${./combine.py} ${generated}/${family} ${
            ../../../services + "/${family}/tests/validation.json"
          } "$out"
        '')
      );
  python = pkgs.callPackage ../../../python { };
  check =
    frontend:
    pkgs.runCommand "validation-${frontend}"
      {
        nativeBuildInputs = [ python.components.runtime.environment ];
      }
      ''
        python ${./check.py} ${frontend} ${cases}
        touch "$out"
      '';
in
rec {
  validation-cases = cases;
  validation-cli = check "cli";
  validation-json-schema = check "json-schema";
  validation = pkgs.linkFarm "validation" {
    cli = validation-cli;
    json-schema = validation-json-schema;
    nixos = validation-nixos;
  };
  # Evaluate build products here to keep flake evaluation independent of builds.
  validation-nixos = pkgs.runCommand "validation-nixos" { nativeBuildInputs = [ pkgs.nix ]; } ''
    for directory in ${cases}/*/*/*; do
      nix-instantiate --store dummy:// --eval --strict --json \
        --arg lib 'import ${pkgs.path}/lib' --argstr directory "$directory" \
        ${../../../lib}/tests/schema.nix
    done
    touch "$out"
  '';
}
