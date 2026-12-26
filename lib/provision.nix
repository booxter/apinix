{
  service,
  isAdmin,
  serverArgs ? (_: [ ]),
  serverEnvironment ? (_: { }),
  isLocal ? (_: true),
  directories ? (_: [ ]),
  workingDirectory ? (server: server.dataDir),
}:
{
  apinixRuntimes,
  config,
  lib,
  utils,
  ...
}:
let
  cfg = server.apinix;
  server = config.services.${service};
  title = lib.strings.toSentenceCase service;
  adminName = cfg.provision.administrator;
  adminConfig = cfg.resources.users.${adminName} or { };
  setupUnit = "apinix-${service}-setup";
  apiKeyFile = "/var/lib/${setupUnit}/api-key";
in
{
  options.services.${service}.apinix.provision.administrator = lib.mkOption {
    type = lib.types.nullOr lib.types.nonEmptyStr;
    default = null;
    visible = cfg.resources ? users;
    description = "Name of the declared administrator for a new local ${title} server.";
  };

  config = lib.mkIf (cfg.enable && adminName != null) {
    services.${service}.apinix.apiKeyFile = lib.mkDefault apiKeyFile;
    assertions = [
      {
        assertion = adminConfig ? passwordFile && isAdmin adminConfig;
        message =
          if cfg.resources ? users then
            "Declare the initial ${title} user with passwordFile and active administrator privileges."
          else
            "This ${title} package has no user options. Complete setup and set services.${service}.apinix.apiKeyFile.";
      }
      {
        assertion = cfg.apiKeyFile == apiKeyFile && isLocal cfg;
        message = "${title} provisioning manages its own local API key and requires the default URL.";
      }
    ];

    systemd.services = {
      ${service} = {
        requires = [ "${setupUnit}.service" ];
        after = [ "${setupUnit}.service" ];
      };
      ${setupUnit} = {
        description = "Initialize ${title} on private loopback";
        environment = serverEnvironment server;
        unitConfig.ConditionPathExists = "!${apiKeyFile}";
        serviceConfig = {
          Type = "oneshot";
          TimeoutStartSec = 120;
          User = server.user;
          Group = server.group;
          PrivateNetwork = true;
          UMask = "0077";
          StateDirectory = [ setupUnit ] ++ directories server;
          StateDirectoryMode = "0700";
          WorkingDirectory = workingDirectory server;
          LoadCredential = "password:${adminConfig.passwordFile or "/dev/null"}";
          ExecStart = utils.escapeSystemdExecArgs (
            [
              (lib.getExe' apinixRuntimes.${service} "apinix-${service}-provision")
              adminName
              (lib.getExe server.package)
            ]
            ++ serverArgs server
          );
        };
      };
    };
  };
}
