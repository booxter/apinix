{
  lib,
  runCommand,
  releases,
}:
let
  matchesVersion =
    release: version:
    let
      schema = builtins.fromJSON (builtins.readFile (release.schemaFile version));
      prefix = "/api/v${toString version}/";
      routes = builtins.attrValues schema.sections ++ builtins.attrValues schema.resources;
    in
    routes != [ ] && builtins.all (route: lib.hasPrefix prefix route.path) routes;

  checkRelease =
    release:
    release.availableApis != [ ] && builtins.all (matchesVersion release) release.availableApis;
in
assert builtins.all checkRelease (builtins.attrValues releases);
runCommand "check-servarr-versions" { } "touch $out"
