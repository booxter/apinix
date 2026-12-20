let
  directory = ./schemas/jellyfin;
  registry = import ../../lib/releases.nix {
    family = "jellyfin";
    applications.jellyfin = { };
    generate = pkgs: _: pkgs.callPackage ./schema.nix { };
  };
in
{
  inherit (registry) releases schemas;
  python.runtime = {
    scripts.apinix-jellyfin-provision = "apinix.jellyfin.provision:main";
    checkEnv.JELLYFIN_SCHEMAS = "${directory}";
  };
  module =
    { config, lib, ... }:
    let
      cfg = config.apinix.jellyfin;
    in
    {
      imports = [
        ./provision.nix
        (import ../../lib/service.nix {
          inherit directory;
          name = "jellyfin";
          adapter = "jellyfin";
          inherit (cfg) url;
        })
      ];

      options.apinix.jellyfin.url = lib.mkOption {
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
    { pkgs, module }:
    pkgs.lib.optionalAttrs pkgs.stdenv.hostPlatform.isLinux {
      jellyfin-provision = import ./tests/provision.nix { inherit pkgs module; };
      jellyfin = import ./tests {
        inherit pkgs module;
        schemaFile = (registry.releases pkgs).jellyfin.schemaFile null;
      };
    };
}
