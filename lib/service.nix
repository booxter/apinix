{
  name,
  adapter ? name,
  directory,
  url,
  versioned ? false,
  untestedApis ? [ ],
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
  title = lib.strings.toSentenceCase name;
  cfg = server.apinix;
  server = config.services.${name};
  versionOptions = import ./version-options.nix { inherit lib; };
  selectedSchema = (import ./versions.nix { inherit lib; }).select {
    inherit directory;
    inherit (cfg) strictVersions;
    packageVersion =
      let
        version = server.package.version or null;
      in
      if builtins.isString version && version != "" then
        version
      else
        throw "Apinix needs a version on services.${name}.package to choose its schema.";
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
        name
        "apinix"
        "settings"
        key
      ];
    } section.settings;
  mayRestart = lib.any (key: schema.sections.${key}.restart or false) (
    builtins.attrNames (nonempty cfg.settings)
  );
  restart = pkgs.writeShellScript "apinix-restart-${name}" ''
    set -eu
    marker=/var/lib/apinix-${name}/restart-required
    if test -f "$marker"; then
      ${lib.getExe' pkgs.systemd "systemctl"} restart ${name}.service
      ${lib.getExe' pkgs.coreutils "rm"} -f "$marker"
    fi
  '';
  collectionOption = import ./collection-option.nix {
    inherit lib;
    prefix = [
      "services"
      name
      "apinix"
      "resources"
    ];
  };

  # An empty entry declares existence. Only omit empty collections.
  nonempty = lib.filterAttrs (_: values: values != { } && values != [ ]);
  manifest = (pkgs.formats.json { }).generate "${name}-settings.json" {
    settings = nonempty cfg.settings;
    resources = nonempty cfg.resources;
  };
  credentialPaths = (import ./credentials.nix { inherit lib; }).collectPaths schema cfg;

  command = action: [
    (lib.getExe apinixRuntimes.${adapter})
    action
    adapter
    "--url"
    url
    "--schema"
    "${schemaFile}"
    "--config"
    manifest
    "--state"
    "/var/lib/apinix-${name}/credentials.json"
    "--api-key-file"
  ];
  preview = command "preview" ++ [ cfg.apiKeyFile ];
in
{
  imports = [ versionOptions.global ];

  options.services.${name}.apinix = {
    enable = lib.mkEnableOption "declarative ${title} settings";
    apiKeyFile = lib.mkOption {
      type = lib.types.strMatching "/.*";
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
        options = lib.mapAttrs collectionOption schema.resources;
      };
      default = { };
    };
  }
  // versionOptions.forService config.apinix
  // lib.optionalAttrs versioned {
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
        versioned && builtins.elem cfg.apiVersion untestedApis
      ) "Apinix has no integration test for ${title} ${schemaVersion} API v${toString cfg.apiVersion}.";

    assertions = [
      {
        assertion = server.enable;
        message = "Apinix requires services.${name}.enable.";
      }
      {
        assertion = schemaVersion == schema.version;
        message = "Apinix expected the ${title} ${schemaVersion} schema, got ${schema.version}.";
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
      # A hard dependency would stop this unit during its own restart request.
      requires = lib.optional (!mayRestart) "${name}.service";
      wants = lib.optional mayRestart "${name}.service";
      wantedBy = [ "multi-user.target" ];
      serviceConfig = {
        Type = "oneshot";
        DynamicUser = true;
        StateDirectory = "apinix-${name}";
        StateDirectoryMode = "0700";
        LoadCredential = [
          "api-key:${cfg.apiKeyFile}"
        ]
        ++ map (path: "${builtins.hashString "sha256" path}:${path}") credentialPaths;
        ExecStart = utils.escapeSystemdExecArgs (command "apply") + " %d/api-key";
        ExecStartPost = lib.optional mayRestart "+${restart}";
      };
    };
  };
}
