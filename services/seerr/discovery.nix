{
  callPackage,
  runCommand,
  seerr,
  jq,
  nodejs,
}:
let
  capture = callPackage ../../lib/capture.nix { };
  generator = callPackage ../../nix/ts-json-schema-generator.nix { };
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
  api=$(${jq}/bin/jq -er '.servers[0].url | capture("/(?<version>v[0-9]+)$").version' openapi.json)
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
  ${nodejs}/bin/node ${./inputs.cjs} ${seerr.src}/server \
    ${generator}/lib/node_modules/ts-json-schema-generator/node_modules/typescript
  ${nodejs}/bin/node "$TMPDIR/validator.cjs" ${seerr}/share/node_modules/zod > models/blocklistAdd.json
  ${generator}/bin/ts-json-schema-generator --path "$TMPDIR/inputs.ts" \
    --type '*' --no-type-check --no-ref-encode --out models/inputs.json
''
