{ pkgs, module }:
name:
{ apiVersion }:
let
  section = if name == "prowlarr" then "ui" else "mediamanagement";
  key = "apinix-${name}-test-key";
  port = 8787;
  cases = {
    mediamanagement = {
      managed = {
        copyUsingHardlinks = false;
        recycleBinCleanupDays = 17;
      }
      // pkgs.lib.optionalAttrs (name == "sonarr") {
        seasonPackUpgradeThreshold = 87.5;
      };
      drift.copyUsingHardlinks = true;
      unmanaged.minimumFreeSpaceWhenImporting = 321;
    };
    ui = {
      managed = {
        showRelativeDates = false;
        firstDayOfWeek = 1;
      };
      drift.showRelativeDates = true;
      unmanaged.enableColorImpairedMode = true;
    };
  };
  test = cases.${section};
in
pkgs.testers.runNixOSTest {
  name = "apinix-${name}";
  containers.machine = {
    imports = [ module ];
    services.${name} = {
      enable = true;
      settings.auth.apiKey = key;
      settings.server.port = port;
    };
    apinix.${name} = {
      enable = true;
      apiKeyFile = toString (pkgs.writeText "test-api-key" key);
      settings.${section} = test.managed;
    };
    environment.etc."test.json".text = builtins.toJSON {
      inherit name key test;
      url = "http://127.0.0.1:${toString port}/api/v${toString apiVersion}/config/${section}";
    };
  };
  testScript = builtins.readFile ./test.py;
}
