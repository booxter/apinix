{
  lib,
  runCommand,
  sonarr,
}:
let
  versions = import ./versions.nix { inherit lib; };
  release = {
    directory = ../services/servarr/schemas/sonarr;
    packageVersion = sonarr.version;
  };
  all = versions release;
  partial = versions (release // { untested = [ all.default ]; });
  none = versions (release // { untested = all.available; });
  missing = versions (release // { packageVersion = "missing"; });
in
assert all.default > 3;
assert partial.default < all.default;
assert partial.schemaFile all.default == all.schemaFile all.default;
assert !(builtins.tryEval none.default).success;
assert !(builtins.tryEval (all.schemaFile 99)).success;
assert !(builtins.tryEval missing.default).success;
runCommand "check-api-versions" { } "touch $out"
