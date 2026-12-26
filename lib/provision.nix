{
  service,
  validAdmin,
  arguments ? (_: [ ]),
  environment ? (_: { }),
  local ? (_: true),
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
  name = cfg.provision.administrator;
  admin = cfg.resources.users.${name} or { };
  state = "apinix-${service}-setup";
  key = "/var/lib/${state}/api-key";
in
{
  options.services.${service}.apinix.provision.administrator = lib.mkOption {
    type = lib.types.nullOr lib.types.nonEmptyStr;
    default = null;
    visible = cfg.resources ? users;
    description = "Name of the declared administrator for a new local ${title} server.";
  };

  config = lib.mkIf (cfg.enable && name != null) {
    services.${service}.apinix.apiKeyFile = lib.mkDefault key;
    assertions = [
      {
        assertion = admin ? passwordFile && validAdmin admin;
        message =
          if cfg.resources ? users then
            "Declare the initial ${title} user with passwordFile and active administrator privileges."
          else
            "This ${title} package has no user options. Complete setup and set services.${service}.apinix.apiKeyFile.";
      }
      {
        assertion = cfg.apiKeyFile == key && local cfg;
        message = "${title} provisioning manages its own local API key and requires the default URL.";
      }
    ];

    systemd.services = {
      ${service} = {
        requires = [ "${state}.service" ];
        after = [ "${state}.service" ];
      };
      ${state} = {
        description = "Initialize ${title} on private loopback";
        environment = environment server;
        unitConfig.ConditionPathExists = "!${key}";
        serviceConfig = {
          Type = "oneshot";
          TimeoutStartSec = 120;
          User = server.user;
          Group = server.group;
          PrivateNetwork = true;
          UMask = "0077";
          StateDirectory = [ state ] ++ directories server;
          StateDirectoryMode = "0700";
          WorkingDirectory = workingDirectory server;
          LoadCredential = "password:${admin.passwordFile or "/dev/null"}";
          ExecStart = utils.escapeSystemdExecArgs (
            [
              (lib.getExe' apinixRuntimes.${service} "apinix-${service}-provision")
              name
              (lib.getExe server.package)
            ]
            ++ arguments server
          );
        };
      };
    };
  };
}
