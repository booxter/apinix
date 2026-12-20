{ lib }:
directory:
lib.sort lib.versionOlder (
  builtins.attrNames (lib.filterAttrs (_: kind: kind == "directory") (builtins.readDir directory))
)
