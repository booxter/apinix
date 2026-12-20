{
  radarr,
  runCommand,
  jq,
}:
runCommand "radarr-settings-${radarr.version}.json" { nativeBuildInputs = [ jq ]; } ''
  jq -eS --arg version "${radarr.version}" -f ${./schema.jq} \
    ${radarr.src}/src/Radarr.Api.V3/openapi.json > "$out"
''
