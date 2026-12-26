{ pkgs }:
let
  check =
    pins:
    (import ../releases/compatibility.nix {
      inherit (pkgs) lib;
      inherit pins;
      services.example = {
        compatibility.tool = ../../lib/tests/fixtures/example;
        skipPackageChecks.first = [ "1" ];
      };
      schemas = builtins.mapAttrs (_: _: {
        family = "example";
      }) pins;
    }).errors;
  releases = {
    first."1".compatibility.tool = "1";
    second."2".compatibility.tool = "2";
    second."3".compatibility.tool = "3";
  };
  shared = releases // {
    third."1".compatibility.tool = "1";
  };
in
assert check releases == [ ];
assert
  check (removeAttrs shared [ "first" ]) == [
    "example: stale package check exception for first 1"
  ];
assert
  check (removeAttrs releases [ "first" ]) == [
    "example: unused tool/1"
    "example: stale package check exception for first 1"
  ];
pkgs.runCommand "check-compatibility" { } "touch $out"
