{ pkgs, module }:
let
  key = "apinix-radarr-test-key";
in
pkgs.testers.runNixOSTest {
  name = "apinix-radarr";
  containers.machine = {
    imports = [ module ];
    services.radarr = {
      enable = true;
      settings.auth.apiKey = key;
      settings.server.port = 8787;
    };
    apinix.radarr = {
      enable = true;
      apiKeyFile = toString (pkgs.writeText "test-api-key" key);
      settings.mediamanagement = {
        copyUsingHardlinks = false;
        recycleBinCleanupDays = 17;
      };
    };
  };
  testScript = builtins.readFile ./test.py;
}
