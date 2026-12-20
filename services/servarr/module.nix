name:
{ apiVersion }:
{
  config,
  lib,
  pkgs,
  utils,
  ...
}:
let
  title = lib.strings.toSentenceCase name;
  cfg = config.apinix.${name};
  server = config.services.${name};
  schemaFile = ./schemas + "/${name}/${pkgs.${name}.version}/v${toString apiVersion}.json";
  schema = builtins.fromJSON (builtins.readFile schemaFile);
  sectionOption = import ../../lib/options.nix { inherit lib; };
  runtime = pkgs.callPackage ../../runtime { };
  declared = lib.filterAttrs (_: values: values != { }) cfg.settings;
  manifest = (pkgs.formats.json { }).generate "${name}-settings.json" declared;
  command = [
    (lib.getExe runtime)
    "--url"
    "http://127.0.0.1:${toString server.settings.server.port}"
    "--schema"
    "${schemaFile}"
    "--manifest"
    manifest
    "--api-key-file"
  ];
  preview = command ++ [
    cfg.apiKeyFile
    "--preview"
  ];
in
{
  options.apinix.${name} = {
    enable = lib.mkEnableOption "declarative ${title} settings";
    apiKeyFile = lib.mkOption {
      type = lib.types.strMatching "/.*";
      description = "Absolute path to a runtime file containing ${title}'s API key.";
    };
    settings = lib.mapAttrs (_: section: sectionOption section.settings) schema.sections;
  };

  config = lib.mkIf cfg.enable {
    assertions = [
      {
        assertion = server.enable;
        message = "Apinix requires services.${name}.enable.";
      }
      {
        assertion = server.package.version == schema.version;
        message = "Apinix expects ${title} ${schema.version}, got ${server.package.version}.";
      }
    ];

    environment.systemPackages = [
      (pkgs.writeShellScriptBin "apinix-${name}-preview" ''
        exec ${lib.escapeShellArgs preview}
      '')
    ];

    systemd.services."apinix-${name}" = {
      description = "Apply ${title} settings";
      after = [ "${name}.service" ];
      requires = [ "${name}.service" ];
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
