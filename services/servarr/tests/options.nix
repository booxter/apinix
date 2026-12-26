{
  module,
  pkgs,
  runCommand,
}:
let
  system = import (pkgs.path + "/nixos/lib/eval-config.nix") {
    system = "x86_64-linux";
    modules = [
      module
      {
        services.prowlarr.enable = true;
        services.prowlarr.apinix = {
          enable = true;
          apiKeyFile = "/run/key";
          resources.indexer = {
            first.secretFiles.apiKey = "/run/shared";
            second.secretFiles.apiKey = "/run/shared";
          };
        };
      }
    ];
  };
in
assert
  system.config.systemd.services.apinix-prowlarr.serviceConfig.LoadCredential == [
    "api-key:/run/key"
    "${builtins.hashString "sha256" "/run/shared"}:/run/shared"
  ];
runCommand "check-servarr-options" { } "touch $out"
