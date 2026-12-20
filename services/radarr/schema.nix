{
  callPackage,
  lib,
  radarr,
  runCommand,
}:
let
  extractor = callPackage ../../schema { };
  source = "${radarr.src}/src/Radarr.Api.V3/openapi.json";
  exclude = [
    # Updates use the ID returned by the running server.
    "id"

    # Migration 167 removed this setting, but the API still advertises it.
    "pathsDefaultStatic"
  ];
in
runCommand "radarr-settings-${radarr.version}.json" { nativeBuildInputs = [ extractor ]; } ''
  apinix-schema ${source} \
    --version ${radarr.version} \
    --path /api/v3/config/mediamanagement \
    --exclude ${lib.escapeShellArgs exclude} > "$out"
''
