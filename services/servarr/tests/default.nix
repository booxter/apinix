{ pkgs, module }:
name:
{ apiVersion, schemaFile }:
let
  schema = builtins.fromJSON (builtins.readFile schemaFile);
  key = "apinix-${name}-test-key";
  port = 8787;

  ui = {
    managed = {
      showRelativeDates = false;
      firstDayOfWeek = 1;
    }
    // pkgs.lib.optionalAttrs (schema.sections.ui.settings.properties ? headerColor) {
      headerColor = "gradient";
    };
    drift.showRelativeDates = true;
    unmanaged.enableColorImpairedMode = true;
  };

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

  development = {
    managed.logRotate = 12;
    drift.logRotate = 24;
    unmanaged.logSql = true;
  };

  sections =
    if name == "prowlarr" then { inherit ui development; } else { inherit ui mediamanagement; };
in
pkgs.testers.runNixOSTest {
  name = "apinix-${name}-v${toString apiVersion}";
  containers.machine = {
    imports = [ module ];
    services.${name} = {
      enable = true;
      settings.auth.apiKey = key;
      settings.server.port = port;
    };
    apinix.${name} = {
      inherit apiVersion;
      enable = true;
      apiKeyFile = toString (pkgs.writeText "test-api-key" key);
      settings = builtins.mapAttrs (_: test: test.managed) sections;
    };
    environment.etc."test.json".text = builtins.toJSON {
      inherit name key sections;
      urls = builtins.mapAttrs (
        _: section: "http://127.0.0.1:${toString port}${section.path}"
      ) schema.sections;
    };
  };
  testScript = builtins.readFile ./test.py;
}
