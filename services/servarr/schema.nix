{
  pkgs,
  lib,
  callPackage,
  runCommand,
}:
name:
{ apiVersion, section }:
let
  package = pkgs.${name};
  version = toString apiVersion;
  api = "${lib.strings.toSentenceCase name}.Api.V${version}";
  extractor = callPackage ../../schema { };
in
runCommand "${name}-settings-${package.version}.json" { nativeBuildInputs = [ extractor ]; } ''
  apinix-schema ${package.src}/src/${api}/openapi.json \
    --version ${package.version} \
    --api-version ${version} --section ${section} > "$out"
''
