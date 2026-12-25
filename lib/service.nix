{
  name,
  adapter ? name,
  directory,
  url,
  versioned ? false,
  untested ? [ ],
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
  versions = import ./versions.nix { inherit lib; } {
    inherit directory;
    strict = cfg.strictVersions;
    packageVersion =
      let
        version = server.package.version or null;
      in
      if builtins.isString version && version != "" then
        version
      else
        throw "Apinix needs a version on services.${name}.package to choose its schema.";
    inherit untested;
  };
  inherit (versions) packageVersion schemaVersion;
  schemaFile = versions.schemaFile (cfg.apiVersion or null);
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
      ${pkgs.systemd}/bin/systemctl restart ${name}.service
      ${pkgs.coreutils}/bin/rm -f "$marker"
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
  # Follow declared values only, including credentials inside lists of objects.
  secretPaths =
    model: value:
    if model ? secretFor then
      [ value ]
    else if model ? items then
      lib.concatMap (secretPaths model.items) value
    else if model ? properties then
      lib.concatLists (
        lib.mapAttrsToList (name: item: secretPaths (model.properties.${name} or { }) item) value
      )
    else
      [ ];
  settingsCredentials = lib.concatLists (
    lib.mapAttrsToList (key: value: secretPaths schema.sections.${key}.settings value) cfg.settings
  );

  resourceCredentials = lib.concatLists (
    lib.mapAttrsToList (
      key: entries:
      let
        model = schema.resources.${key};
        variant = model.variant or { };
      in
      if model.keyed or false then
        secretPaths model.settings entries
      else
        lib.concatMap (
          entry:
          secretPaths model.settings entry
          ++ lib.optionals (variant ? secrets) (builtins.attrValues (entry.${variant.secrets} or { }))
        ) (if builtins.isList entries then entries else builtins.attrValues entries)
    ) cfg.resources
  );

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
  imports = [ ./version-policy.nix ];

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
  // import ./version-options.nix {
    inherit lib;
    defaults = config.apinix;
  }
  // lib.optionalAttrs versioned {
    apiVersion = lib.mkOption {
      type = lib.types.ints.positive;
      inherit (versions) default;
      defaultText = "Highest tested API version";
      description = "API version used for ${title} settings and requests.";
    };
  };

  config = lib.mkIf cfg.enable {
    warnings =
      lib.optional (cfg.warnOnVersionFallback && packageVersion != schemaVersion)
        "Apinix has no schema for ${title} ${packageVersion}. Using the schema for ${schemaVersion}. Compatibility is unverified."
      ++ lib.optional (
        versioned && builtins.elem cfg.apiVersion untested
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
        ++ map (path: "${builtins.hashString "sha256" path}:${path}") (
          lib.unique (settingsCredentials ++ resourceCredentials)
        );
        ExecStart = utils.escapeSystemdExecArgs (command "apply") + " %d/api-key";
        ExecStartPost = lib.optional mayRestart "+${restart}";
      };
    };
  };
}
