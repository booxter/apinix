name:
{
  untested ? [ ],
}:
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
  versions = import ../../lib/versions.nix { inherit lib; } {
    directory = ./schemas + "/${name}";
    packageVersion = server.package.version;
    inherit untested;
  };
  schemaFile = versions.schemaFile cfg.apiVersion;
  schema = builtins.fromJSON (builtins.readFile schemaFile);
  sectionOption = import ../../lib/options.nix { inherit lib; };
  runtime = pkgs.callPackage ../../runtime { };
  collectionOption = import ../../lib/collection-option.nix { inherit lib; };

  # An empty entry declares existence. Only omit empty collections.
  nonempty = lib.filterAttrs (_: values: values != { });
  manifest = (pkgs.formats.json { }).generate "${name}-settings.json" {
    settings = nonempty cfg.settings;
    resources = nonempty cfg.resources;
  };
  credentials = lib.unique (
    lib.concatMap (
      entries:
      lib.concatMap (entry: builtins.attrValues (entry.secretFiles or { })) (builtins.attrValues entries)
    ) (builtins.attrValues cfg.resources)
  );
  command = [
    (lib.getExe runtime)
    "servarr"
    "--url"
    "http://127.0.0.1:${toString server.settings.server.port}"
    "--schema"
    "${schemaFile}"
    "--manifest"
    manifest
    "--state"
    "/var/lib/apinix-${name}/credentials.json"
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
    apiVersion = lib.mkOption {
      type = lib.types.ints.positive;
      inherit (versions) default;
      defaultText = "Highest tested API version";
      description = "API version used for ${title} settings and requests.";
    };
    # Defer section options until the package and API version are known.
    settings = lib.mkOption {
      type = lib.types.submodule {
        options = lib.mapAttrs (_: section: sectionOption section.settings) schema.sections;
      };
      default = { };
    };
    resources = lib.mkOption {
      type = lib.types.submodule {
        options = lib.mapAttrs collectionOption schema.resources;
      };
      default = { };
      # Plugins and partial updates may bypass implementation-specific types.
      # Reject inline keys before the manifest can enter the store.
      apply = lib.mapAttrs (
        resource:
        lib.mapAttrs (
          key: entry:
          if entry ? fields.apiKey then throw "${name}.${resource}.${key}: use secretFiles.apiKey" else entry
        )
      );
    };
  };

  config = lib.mkIf cfg.enable {
    warnings = lib.optional (builtins.elem cfg.apiVersion untested) "Apinix has no integration test for ${title} ${server.package.version} API v${toString cfg.apiVersion}.";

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
        StateDirectory = "apinix-${name}";
        StateDirectoryMode = "0700";
        LoadCredential = [
          "api-key:${cfg.apiKeyFile}"
        ]
        ++ map (path: "${builtins.hashString "sha256" path}:${path}") credentials;
        ExecStart = utils.escapeSystemdExecArgs command + " %d/api-key";
      };
    };
  };
}
