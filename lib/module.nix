{
  service,
  family ? service,
  schemaDir,
  url,
  hasApiVersions ? false,
  untestedApis ? [ ],
  resumeAfterRestart ? false,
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
  title = lib.strings.toSentenceCase service;
  cfg = server.apinix;
  server = config.services.${service};
  sharedOptions = import ./shared-options.nix { inherit lib; };
  selectedSchema = (import ./versions.nix { inherit lib; }).select {
    directory = schemaDir;
    inherit (cfg) strictVersions;
    packageVersion =
      let
        version = server.package.version or null;
      in
      if builtins.isString version && version != "" then
        version
      else
        throw "Apinix needs a version on services.${service}.package to choose its schema.";
    inherit untestedApis;
  };
  inherit (selectedSchema) packageVersion schemaVersion;
  schemaFile = selectedSchema.schemaFile (cfg.apiVersion or null);
  schema = builtins.fromJSON (builtins.readFile schemaFile);
  sectionOption =
    key: section:
    import ./options.nix {
      inherit lib;
      path = [
        "services"
        service
        "apinix"
        "settings"
        key
      ];
    } section.settings;
  restartAfterApply = lib.any (key: schema.sections.${key}.restart or false) (
    builtins.attrNames (omitEmptyCollections cfg.settings)
  );
  mayRestart = restartAfterApply || resumeAfterRestart;
  restart = "${lib.getExe' pkgs.systemd "systemctl"} restart ${service}.service";
  restartScript = pkgs.writeShellScript "apinix-restart-${service}" ''
    set -eu
    marker=/var/lib/apinix-${service}/restart-required
    if test -f "$marker"; then
      ${restart}
      ${lib.getExe' pkgs.coreutils "rm"} -f "$marker"
    fi
  '';
  resourceOption = import ./resources.nix {
    inherit lib;
    prefix = [
      "services"
      service
      "apinix"
      "resources"
    ];
  };

  # An empty entry declares existence. Only omit empty collections.
  omitEmptyCollections = lib.filterAttrs (_: values: values != { } && values != [ ]);
  inline = omitEmptyCollections cfg.resources;
  absolutePath = lib.types.strMatching "/.*";
  resourceFile = lib.types.coercedTo absolutePath (path: { inherit path; }) (
    lib.types.submodule {
      options = {
        path = lib.mkOption {
          type = absolutePath;
          description = "Absolute path to the private collection.";
        };
        format = lib.mkOption {
          type = lib.types.enum [
            "yaml"
            "json"
          ];
          default = "yaml";
          description = "Format of the collection file.";
        };
      };
    }
  );
  configFile = (pkgs.formats.json { }).generate "${service}-settings.json" {
    settings = omitEmptyCollections cfg.settings;
    resources = inline;
    inherit (cfg) resourceFiles;
  };
  credentialPaths = (import ./credentials.nix { inherit lib; }).collectPaths schema cfg;

  apinixCommand = action: [
    (lib.getExe apinixRuntimes.${family})
    action
    family
    "--url"
    url
    "--schema"
    "${schemaFile}"
    "--config"
    configFile
    "--state"
    "/var/lib/apinix-${service}/credentials.json"
    "--api-key-file"
  ];
  preview = apinixCommand "preview" ++ [ cfg.apiKeyFile ];
  apply = utils.escapeSystemdExecArgs (apinixCommand "apply") + " %d/api-key";
  marker = "/run/apinix-${service}/resume";
  restartIfRequested = pkgs.writeShellScript "apinix-restart-if-requested" ''
    if test -f ${marker}; then
      exec ${restart}
    fi
  '';
  resume = pkgs.writeShellScript "apinix-resume" ''
    set -eu
    if test -f ${marker}; then
      ${lib.getExe' pkgs.coreutils "rm"} ${marker}
      exec "$@"
    fi
  '';
  # Only systemctl runs as root. Allow installation and activation to each
  # need a restart. The final apply must converge or fail the oneshot.
  resumableApply = "${apply} --restart-marker ${marker}";
  attempts = [
    resumableApply
    "+${restartIfRequested}"
    "${resume} ${resumableApply}"
    "+${restartIfRequested}"
    "${resume} ${apply}"
  ];
in
{
  imports = [ sharedOptions.global ];

  options.services.${service}.apinix = {
    enable = lib.mkEnableOption "declarative ${title} settings";
    apiKeyFile = lib.mkOption {
      type = absolutePath;
      description = "Absolute path to a runtime file containing ${title}'s API key.";
    };
    # Defer section options until the package and API version are known.
    settings = lib.mkOption {
      type = lib.types.submodule {
        options = lib.mapAttrs sectionOption schema.sections;
      };
      default = { };
    };
    resources = lib.mkOption {
      type = lib.types.submodule {
        options = lib.mapAttrs resourceOption schema.resources;
      };
      apply = import ./references.nix {
        inherit lib;
        files = cfg.resourceFiles;
      } schema.resources;
      default = { };
    };
    resourceFiles = lib.mkOption {
      description = "Private collections loaded from YAML or JSON files at runtime.";
      type = lib.types.submodule {
        options = lib.mapAttrs (
          name: _:
          lib.mkOption {
            type = lib.types.nullOr resourceFile;
            default = null;
            description = "Private ``${name}`` collection. A path alone selects YAML.";
          }
        ) schema.resources;
      };
      default = { };
      apply =
        paths:
        let
          files = lib.filterAttrs (_: path: path != null) paths;
          # References can check which collections are private without
          # forcing their values while evaluating inline entries.
          check =
            name: file:
            if inline ? ${name} then
              throw "Choose resources or resourceFiles for ${service}: ${name}"
            else
              file;
        in
        lib.mapAttrs check files;
    };
  }
  // sharedOptions.forService config.apinix
  // lib.optionalAttrs hasApiVersions {
    apiVersion = lib.mkOption {
      type = lib.types.ints.positive;
      default = selectedSchema.defaultApi;
      defaultText = "Highest tested API version";
      description = "API version used for ${title} settings and requests.";
    };
  };

  config = lib.mkIf cfg.enable {
    warnings =
      lib.optional (cfg.warnOnVersionFallback && packageVersion != schemaVersion)
        "Apinix has no schema for ${title} ${packageVersion}. Using the schema for ${schemaVersion}. Compatibility is unverified."
      ++ lib.optional (
        hasApiVersions && builtins.elem cfg.apiVersion untestedApis
      ) "Apinix has no integration test for ${title} ${schemaVersion} API v${toString cfg.apiVersion}.";

    assertions = [
      {
        assertion = server.enable;
        message = "Apinix requires services.${service}.enable.";
      }
      {
        assertion = schemaVersion == schema.version;
        message = "Apinix expected the ${title} ${schemaVersion} schema, got ${schema.version}.";
      }
    ];

    environment.systemPackages = [
      (pkgs.writeShellScriptBin "apinix-${service}-preview" ''
        exec ${lib.escapeShellArgs preview}
      '')
    ];

    systemd.timers."apinix-${service}" = lib.mkIf (cfg.reconcileInterval != null) {
      wantedBy = [ "timers.target" ];
      timerConfig.OnUnitInactiveSec = cfg.reconcileInterval;
    };

    systemd.services."apinix-${service}" = {
      description = "Apply ${title} settings";
      after = [ "${service}.service" ];
      # A hard dependency would stop this unit during its own restart request.
      requires = lib.optional (!mayRestart) "${service}.service";
      wants = lib.optional mayRestart "${service}.service";
      wantedBy = [ "multi-user.target" ];
      serviceConfig = {
        Type = "oneshot";
        DynamicUser = true;
        StateDirectory = "apinix-${service}";
        StateDirectoryMode = "0700";
        LoadCredential = [
          "api-key:${cfg.apiKeyFile}"
        ]
        ++ map (path: "${builtins.hashString "sha256" path}:${path}") credentialPaths;
        RuntimeDirectory = lib.optional resumeAfterRestart "apinix-${service}";
        ExecStart = if resumeAfterRestart then attempts else apply;
        ExecStartPost = lib.optional restartAfterApply "+${restartScript}";
      };
    };
  };
}
