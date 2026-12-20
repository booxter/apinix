{
  callPackage,
  radarr,
  runCommand,
}:
let
  inherit ((import ./applications.nix).radarr) apiVersion section;
  version = toString apiVersion;
  extractor = callPackage ../../schema { };
  source = "${radarr.src}/src/Radarr.Api.V${version}/openapi.json";
in
runCommand "radarr-settings-${radarr.version}.json" { nativeBuildInputs = [ extractor ]; } ''
  apinix-schema ${source} \
    --version ${radarr.version} \
    --path /api/v${version}/config/${section} > "$out"
''
