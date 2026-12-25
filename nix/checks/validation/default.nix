{ pkgs, services }:
let
  inherit (pkgs) lib;
  generate =
    family:
    let
      root = ../../../services + "/${family}";
    in
    ''
      python ${./generate.py} ${root + "/schemas"} ${root + "/tests/validation.json"} "$out"
    '';
  cases = pkgs.runCommand "validation-cases" {
    nativeBuildInputs = [ pkgs.python3 ];
  } (lib.concatMapStringsSep "\n" generate (builtins.attrNames services));
  python = pkgs.callPackage ../../../python { };
  check =
    frontend:
    pkgs.runCommand "validation-${frontend}"
      {
        nativeBuildInputs = [ python.environments.runtime ];
      }
      ''
        python ${./check.py} ${frontend} ${cases}
        touch "$out"
      '';
in
{
  validation-cases = cases;
  validation-cli = check "cli";
  validation-json-schema = check "json-schema";
}
