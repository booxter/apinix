{
  callPackage,
  runCommand,
  seerr,
}:
let
  capture = callPackage ../../lib/capture.nix { };
in
runCommand "seerr-upstream-${seerr.version}" { } ''
  mkdir -p "$out/${seerr.version}"
  cd "$out/${seerr.version}"
  ${capture.yaml "${seerr.src}/seerr-api.yml"}
  ${capture.typescript {
    inherit (seerr) src;
    file = "server/lib/settings/index.ts";
    symbol = "AllSettings";
  }}
''
