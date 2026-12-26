{ pkgs, lib }:
{
  version ? "1",
  sonarrVersion ? "3",
  policy ? { },
  untestedApis ? [ ],
  extra ? { },
}:
let
  service =
    name: untestedApis:
    import ../module.nix {
      service = name;
      inherit untestedApis;
      family = "servarr";
      schemaDir = ./fixtures/example;
      url = "http://127.0.0.1";
      hasApiVersions = true;
    };
in
(import (pkgs.path + "/nixos/lib/eval-config.nix") {
  system = "x86_64-linux";
  modules = [
    (service "radarr" untestedApis)
    (service "sonarr" [ ])
    {
      system.stateVersion = lib.trivial.release;
      _module.args.apinixRuntimes.servarr = pkgs.hello;
      apinix = policy;
      services.radarr = {
        enable = true;
        package = pkgs.emptyDirectory // lib.optionalAttrs (version != null) { inherit version; };
        apinix = {
          enable = true;
          apiKeyFile = "/run/radarr.key";
        }
        // extra;
      };
      services.sonarr = {
        package = pkgs.emptyDirectory // {
          version = sonarrVersion;
        };
        apinix.settings.ui.renamed = true;
      };
    }
  ];
}).config
