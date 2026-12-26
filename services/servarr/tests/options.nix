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
          resourceFiles.tag = "/run/tags";
          resources.indexer = {
            first.secretFiles.apiKey = "/run/shared";
            second.secretFiles.apiKey = "/run/shared";
          };
        };
      }
    ];
  };
  accepts =
    files:
    let
      configured = system.extendModules {
        modules = [ { services.prowlarr.apinix.resourceFiles = files; } ];
      };
    in
    (builtins.tryEval (builtins.deepSeq configured.config.services.prowlarr.apinix.resourceFiles true))
    .success;
in
assert !(accepts { indexer = "/run/indexers"; });
assert !(accepts { notification = "relative"; });
assert
  !(accepts {
    notification = {
      path = "/run/notifications";
      format = "xml";
    };
  });
assert accepts {
  notification = {
    path = "/run/notifications";
    format = "json";
  };
};
assert !(accepts { unknown = "/run/unknown"; });
assert accepts { notification = "/run/notifications"; };
assert
  system.config.systemd.services.apinix-prowlarr.serviceConfig.LoadCredential == [
    "api-key:/run/key"
    "${builtins.hashString "sha256" "/run/shared"}:/run/shared"
    "${builtins.hashString "sha256" "/run/tags"}:/run/tags"
  ];
runCommand "check-servarr-options" { } "touch $out"
