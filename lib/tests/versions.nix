{
  lib,
  runCommand,
}:
let
  versions = import ../versions.nix { inherit lib; };
  release = {
    directory = ./fixtures/example;
    packageVersion = "1";
  };
  all = versions release;
  partial = versions (release // { untested = [ all.default ]; });
  none = versions (release // { untested = all.available; });
  single = versions (release // { packageVersion = "2"; });
  missing = versions (release // { packageVersion = "missing"; });
in
assert single.default == null;
assert builtins.pathExists (single.schemaFile null);
assert !(builtins.tryEval (single.schemaFile 1)).success;
assert all.default == 10;
assert partial.default < all.default;
assert partial.schemaFile all.default == all.schemaFile all.default;
assert !(builtins.tryEval none.default).success;
assert !(builtins.tryEval (all.schemaFile 99)).success;
assert !(builtins.tryEval missing.default).success;
runCommand "check-api-versions" { } "touch $out"
