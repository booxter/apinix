{
  apinixRuntimes,
  config,
  lib,
  utils,
  ...
}:
let
  cfg = config.services.seerr.apinix;
  server = config.services.seerr;
  setup = cfg.provision.jellyfin;
  state = "apinix-seerr-setup";
  key = "/var/lib/${state}/api-key";
in
{
  options.services.seerr.apinix.provision.jellyfin = lib.mkOption {
    default = null;
    description = "Initialize a new local Seerr server using a Jellyfin administrator.";
    type = lib.types.nullOr (
      lib.types.submodule {
        options = {
          administrator = lib.mkOption {
            type = lib.types.nonEmptyStr;
            description = "Jellyfin administrator username.";
          };
          passwordFile = lib.mkOption {
            type = lib.types.strMatching "/.*";
            description = "Absolute path to the initial administrator password file.";
          };
          url = lib.mkOption {
            type = lib.types.nonEmptyStr;
            default = "http://127.0.0.1:8096";
            description = "Jellyfin URL reachable from Seerr.";
          };
        };
      }
    );
  };

  config = lib.mkIf (cfg.enable && setup != null) {
    services.seerr.apinix.apiKeyFile = lib.mkDefault key;
    assertions = [
      {
        assertion = cfg.apiKeyFile == key && cfg.url == "http://127.0.0.1:${toString server.port}";
        message = "Seerr provisioning manages its own local API key and requires the default Seerr URL.";
      }
    ];
    systemd.services = {
      seerr = {
        requires = [ "${state}.service" ];
        after = [ "${state}.service" ];
      };
      apinix-seerr-setup = {
        description = "Initialize Seerr on loopback";
        unitConfig.ConditionPathExists = "!${key}";
        after = [
          "jellyfin.service"
          "apinix-jellyfin.service"
        ];
        environment.CONFIG_DIRECTORY = server.configDir;
        serviceConfig = {
          Type = "oneshot";
          TimeoutStartSec = 120;
          User = "seerr";
          DynamicUser = true;
          UMask = "0077";
          StateDirectory = [ state ] ++ lib.toList config.systemd.services.seerr.serviceConfig.StateDirectory;
          StateDirectoryMode = "0700";
          LoadCredential = "password:${setup.passwordFile}";
          ExecStart = utils.escapeSystemdExecArgs [
            (lib.getExe' apinixRuntimes.seerr "apinix-seerr-provision")
            setup.administrator
            setup.url
            (toString cfg.apiVersion)
            (lib.getExe server.package)
          ];
        };
      };
    };
  };
}
