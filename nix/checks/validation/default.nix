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
in
{
  validation-cases = cases;
}
