{
  callPackage,
  runCommand,
  seerr,
  jq,
}:
let
  capture = callPackage ../../lib/capture.nix { };
in
runCommand "seerr-upstream-${seerr.version}" { } ''
  mkdir -p "$out/${seerr.version}"
  cd "$out/${seerr.version}"
  ${capture.yaml "${seerr.src}/seerr-api.yml"}
  api=$(${jq}/bin/jq -er '.servers[0].url | capture("/(?<version>v[0-9]+)$").version' openapi.json)
  mkdir "$api"
  cd "$api"
  mv ../openapi.json .
  ${capture.typescript {
    inherit (seerr) src;
    file = "server/lib/settings/index.ts";
    symbol = "AllSettings";
  }}
''
