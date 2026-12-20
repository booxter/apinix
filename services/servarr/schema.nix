{
  pkgs,
  lib,
  callPackage,
  runCommand,
}:
name:
{ apiVersion }:
let
  package = pkgs.${name};
  version = toString apiVersion;
  extractor = callPackage ../../schema { };
in
runCommand "${name}-settings-${package.version}.json" { nativeBuildInputs = [ extractor ]; } ''
  apinix-schema ${package.src}/src \
    --application ${lib.strings.toSentenceCase name} \
    --version ${package.version} \
    --api-version ${version} > "$out"
''
