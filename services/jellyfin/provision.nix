{
  config,
  lib,
  pkgs,
  utils,
  ...
}:
let
  cfg = config.apinix.jellyfin;
  server = config.services.jellyfin;
  name = cfg.provision.administrator;
  admin = cfg.resources.users.${name} or { };
  state = "apinix-jellyfin-setup";
  key = "/var/lib/${state}/api-key";
  inherit (pkgs.callPackage ../../python { }) runtime;
in
{
  options.apinix.jellyfin.provision.administrator = lib.mkOption {
    type = lib.types.nullOr lib.types.nonEmptyStr;
    default = null;
    description = "Name of the declared administrator for a new local Jellyfin server.";
  };

  config = lib.mkIf (cfg.enable && name != null) {
    apinix.jellyfin.apiKeyFile = lib.mkDefault key;
    assertions = [
      {
        assertion =
          admin ? passwordFile
          && admin.policy.IsAdministrator or false
          && !(admin.policy.IsDisabled or false);
        message = "Declare the initial Jellyfin administrator with passwordFile and policy.IsAdministrator = true.";
      }
      {
        assertion = cfg.apiKeyFile == key && cfg.url == "http://127.0.0.1:8096";
        message = "Jellyfin provisioning manages its own local API key and requires the default URL.";
      }
    ];

    systemd.services = {
      jellyfin = {
        requires = [ "apinix-jellyfin-setup.service" ];
        after = [ "apinix-jellyfin-setup.service" ];
      };
      apinix-jellyfin-setup = {
        description = "Initialize Jellyfin on private loopback";
        unitConfig.ConditionPathExists = "!${key}";
        serviceConfig = {
          Type = "oneshot";
          TimeoutStartSec = 120;
          User = server.user;
          Group = server.group;
          PrivateNetwork = true;
          UMask = "0077";
          StateDirectory = state;
          StateDirectoryMode = "0700";
          WorkingDirectory = server.dataDir;
          LoadCredential = "password:${admin.passwordFile or "/dev/null"}";
          ExecStart = utils.escapeSystemdExecArgs [
            "${runtime}/bin/apinix-jellyfin-provision"
            name
            (lib.getExe server.package)
            "--datadir"
            server.dataDir
            "--configdir"
            server.configDir
            "--cachedir"
            server.cacheDir
            "--logdir"
            server.logDir
          ];
        };
      };
    };
  };
}
