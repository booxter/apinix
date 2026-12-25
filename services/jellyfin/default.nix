let
  directory = ./schemas/jellyfin;
  registry = import ../../nix/releases/registry.nix {
    family = "jellyfin";
    applications.jellyfin = { };
    discover =
      pkgs: servicePkgs: _:
      pkgs.callPackage ./discovery.nix { inherit (servicePkgs) jellyfin; };
  };
in
{
  inherit (registry) releases schemas;
  compatibility.swaggergen = ./compatibility;
  python = {
    root = ./python;
    checkEnv.JELLYFIN_UPSTREAM = "${./upstream/jellyfin}";
    checkEnv.JELLYFIN_SCHEMAS = "${directory}";
  };
  module =
    { config, lib, ... }:
    let
      cfg = config.services.jellyfin.apinix;
    in
    {
      imports = [
        (import ../../lib/provision.nix {
          service = "jellyfin";
          validAdmin = admin: admin.policy.IsAdministrator or false && !(admin.policy.IsDisabled or false);
          local = settings: settings.url == "http://127.0.0.1:8096";
          arguments = server: [
            "--datadir"
            server.dataDir
            "--configdir"
            server.configDir
            "--cachedir"
            server.cacheDir
            "--logdir"
            server.logDir
          ];
        })
        (import ../../lib/service.nix {
          inherit directory;
          name = "jellyfin";
          adapter = "jellyfin";
          inherit (cfg) url;
        })
      ];

      options.services.jellyfin.apinix.url = lib.mkOption {
        type = lib.types.str;
        default = "http://127.0.0.1:8096";
        description = "Jellyfin server URL, including any base path.";
      };

      config.assertions = lib.optional cfg.enable {
        assertion = !(config.services.jellyfin.forceEncodingConfig && cfg.settings.encoding != { });
        message = "Disable services.jellyfin.forceEncodingConfig before managing encoding with Apinix.";
      };
    };
  docs = ./docs;
  standaloneExamples = [ ./docs/examples/provision.nix ];
  checks =
    {
      pkgs,
      module,
      servicePkgs ? pkgs,
      ...
    }:
    pkgs.lib.optionalAttrs pkgs.stdenv.hostPlatform.isLinux {
      jellyfin-provision = import ./tests/provision.nix { inherit pkgs module; };
      jellyfin = import ./tests {
        inherit pkgs module;
        schemaFile = (registry.releases servicePkgs).jellyfin.schemaFile null;
      };
    };
}
