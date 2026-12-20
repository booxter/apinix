{
  config,
  lib,
  pkgs,
  utils,
  ...
}:
let
  inherit ((import ./applications.nix).radarr) section;
  cfg = config.apinix.radarr;
  server = config.services.radarr;
  schema = builtins.fromJSON (builtins.readFile ./schemas/radarr.json);
  runtime = pkgs.callPackage ../../runtime { };
  manifest = (pkgs.formats.json { }).generate "radarr-media-management.json" cfg.settings.${section};
  command = [
    (lib.getExe runtime)
    "--url"
    "http://127.0.0.1:${toString server.settings.server.port}"
    "--schema"
    "${./schemas/radarr.json}"
    "--manifest"
    manifest
    "--api-key-file"
  ];
in
{
  options.apinix.radarr = {
    enable = lib.mkEnableOption "declarative Radarr settings";
    apiKeyFile = lib.mkOption {
      type = lib.types.strMatching "/.*";
      description = "Absolute path to a runtime file containing Radarr's API key.";
    };
    settings.${section} = import ../../lib/options.nix { inherit lib; } schema.settings;
  };

  config = lib.mkIf cfg.enable {
    assertions = [
      {
        assertion = server.enable;
        message = "Apinix requires services.radarr.enable.";
      }
      {
        assertion = server.package.version == schema.version;
        message = "Apinix expects Radarr ${schema.version}, got ${server.package.version}.";
      }
    ];

    environment.systemPackages = [
      (pkgs.writeShellScriptBin "apinix-radarr-preview" ''
        exec ${
          lib.escapeShellArgs (
            command
            ++ [
              cfg.apiKeyFile
              "--preview"
            ]
          )
        }
      '')
    ];

    systemd.services.apinix-radarr = {
      description = "Apply Radarr media management settings";
      after = [ "radarr.service" ];
      requires = [ "radarr.service" ];
      wantedBy = [ "multi-user.target" ];
      serviceConfig = {
        Type = "oneshot";
        DynamicUser = true;
        LoadCredential = "api-key:${cfg.apiKeyFile}";
        ExecStart = utils.escapeSystemdExecArgs command + " %d/api-key";
      };
    };
  };
}
