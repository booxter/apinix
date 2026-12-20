{
  lib,
  runCommand,
  sonarr,
}:
let
  versions = import ../../../lib/versions.nix { inherit lib; };
  release = {
    directory = ../schemas/sonarr;
    packageVersion = sonarr.version;
  };
  all = versions release;
in
assert builtins.elem 3 all.tested && builtins.elem 5 all.tested;
assert all.default == 5;
runCommand "check-servarr-versions" { } "touch $out"
