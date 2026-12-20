{
  pkgs,
  lib,
  callPackage,
  runCommand,
}:
name:
let
  package = pkgs.${name};
  extractor = callPackage ../../schema { };
in
runCommand "${name}-settings-${package.version}" { nativeBuildInputs = [ extractor ]; } ''
  apinix-schema ${package.src}/src \
    --application ${lib.strings.toSentenceCase name} \
    --version ${package.version} \
    --output "$out/${package.version}"
''
