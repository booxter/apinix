{
  callPackage,
  radarr,
  runCommand,
}:
let
  extractor = callPackage ../../schema { };
  source = "${radarr.src}/src/Radarr.Api.V3/openapi.json";
in
runCommand "radarr-settings-${radarr.version}.json" { nativeBuildInputs = [ extractor ]; } ''
  apinix-schema ${source} \
    --version ${radarr.version} \
    --path /api/v3/config/mediamanagement > "$out"
''
