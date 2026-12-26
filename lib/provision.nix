{
  service,
  isAdmin,
  serverArgs ? (_: [ ]),
  serverEnvironment ? (_: { }),
  isLocal ? (_: true),
}:
{
  apinixRuntimes,
  config,
  lib,
  pkgs,
  utils,
  ...
}:
let
  cfg = server.apinix;
  server = config.services.${service};
  application = config.systemd.services.${service}.serviceConfig;
  title = lib.strings.toSentenceCase service;
  adminName = cfg.provision.administrator;
  adminConfig = cfg.resources.users.${adminName} or { };
  setupUnit = "apinix-${service}-setup";
  directoriesUnit = "${setupUnit}-directories";
  directories = application.StateDirectory or null;
  prepareDirectories = directories != null && directories != [ ] && directories != "";
  dependencies = lib.optional prepareDirectories "${directoriesUnit}.service";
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
      # Setup runs before the application. Have systemd create its directories
      # separately because StateDirectoryMode applies to every path in a unit.
      ${directoriesUnit} = {
        enable = prepareDirectories;
        description = "Prepare ${title} state directories for provisioning";
        unitConfig.ConditionPathExists = "!${apiKeyFile}";
        serviceConfig = {
          Type = "oneshot";
          User = server.user;
          Group = server.group;
          StateDirectory = directories;
          StateDirectoryMode = application.StateDirectoryMode or null;
          ExecStart = "${pkgs.coreutils}/bin/true";
        };
      };
      ${setupUnit} = {
        description = "Initialize ${title} on private loopback";
        requires = dependencies;
        after = dependencies;
        environment = serverEnvironment server;
        unitConfig.ConditionPathExists = "!${apiKeyFile}";
        serviceConfig = {
          Type = "oneshot";
          TimeoutStartSec = 120;
          User = server.user;
          Group = server.group;
          PrivateNetwork = true;
          UMask = "0077";
          StateDirectory = setupUnit;
          StateDirectoryMode = "0700";
          WorkingDirectory = application.WorkingDirectory or null;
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
