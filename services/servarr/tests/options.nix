{
  module,
  pkgs,
  runCommand,
}:
let
  evaluate =
    indexer:
    (import (pkgs.path + "/nixos/lib/eval-config.nix") {
      system = "x86_64-linux";
      modules = [
        module
        {
          services.prowlarr.enable = true;
          services.prowlarr.apinix = {
            enable = true;
            apiKeyFile = "/run/key";
            resources = { inherit indexer; };
          };
        }
      ];
    }).config;

  # Partial updates can omit the implementation, bypassing its field types.
  acceptsPartial =
    fields:
    let
      system = evaluate { sample = { inherit fields; }; };
    in
    (builtins.tryEval (builtins.deepSeq system.services.prowlarr.apinix.resources true)).success;

  shared = evaluate {
    first.secretFiles.apiKey = "/run/shared";
    second.secretFiles.apiKey = "/run/shared";
  };
in
assert
  shared.systemd.services.apinix-prowlarr.serviceConfig.LoadCredential == [
    "api-key:/run/key"
    "${builtins.hashString "sha256" "/run/shared"}:/run/shared"
  ];
assert acceptsPartial { port = 1234; };
assert !(acceptsPartial { password = "inline"; });
runCommand "check-servarr-options" { } "touch $out"
