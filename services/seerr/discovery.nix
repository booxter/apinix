{
  callPackage,
  lib,
  runCommand,
  seerr,
  jq,
  nodejs,
}:
let
  capture = callPackage ../../nix/discovery { };
  model =
    file: symbol:
    capture.typescript {
      inherit (seerr) src;
      inherit symbol;
      file = "server/${file}.ts";
      output = "models/${symbol}.json";
    };
in
runCommand "seerr-upstream-${seerr.version}" { } ''
  mkdir -p "$out/${seerr.version}"
  cd "$out/${seerr.version}"
  ${capture.yaml "${seerr.src}/seerr-api.yml"}
  api=$(${lib.getExe jq} -er '.servers[0].url | capture("/(?<version>v[0-9]+)$").version' openapi.json)
  mkdir "$api"
  cd "$api"
  mkdir models
  mv ../openapi.json .
  ${capture.typescript {
    inherit (seerr) src;
    file = "server/lib/settings/index.ts";
    symbol = "AllSettings";
  }}
  ${model "interfaces/api/overrideRuleInterfaces" "OverrideRuleResultsResponse"}
  ${model "interfaces/api/userSettingsInterfaces" "UserSettingsNotificationsResponse"}
  ${model "constants/discover" "DiscoverSliderType"}
  ${lib.getExe nodejs} ${./inputs.cjs} ${seerr.src}/server \
    ${capture.compiler}
  ${lib.getExe nodejs} "$TMPDIR/validator.cjs" ${seerr}/share/node_modules/zod > models/blocklistAdd.json
  ${lib.getExe capture.generator} --path "$TMPDIR/inputs.ts" \
    --type '*' --no-type-check --no-ref-encode --out models/inputs.json
''
