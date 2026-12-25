{ pkgs }:
let
  check =
    pins:
    (import ../releases/compatibility.nix {
      inherit (pkgs) lib;
      inherit pins;
      services.example = {
        implementations = [
          "legacy"
          "current"
        ];
        skipPackageChecks.first = [ "1" ];
      };
      schemas = builtins.mapAttrs (_: versions: {
        family = "example";
        implementation = version: versions.${version}.implementation;
      }) pins;
    }).errors;
  releases = {
    first."1".implementation = "legacy";
    second."2".implementation = "current";
  };
  shared = releases // {
    third."1".implementation = "legacy";
  };
in
assert check releases == [ ];
assert
  check (removeAttrs shared [ "first" ]) == [
    "example: stale package check exception for first 1"
  ];
assert
  check (removeAttrs releases [ "first" ]) == [
    "example: unused implementation/legacy"
    "example: stale package check exception for first 1"
  ];
pkgs.runCommand "check-compatibility" { } "touch $out"
