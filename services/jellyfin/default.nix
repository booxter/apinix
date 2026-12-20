let
  directory = ./schemas/jellyfin;
  releases = pkgs: {
    jellyfin = pkgs.callPackage ../../lib/versions.nix { } {
      inherit directory;
      packageVersion = pkgs.jellyfin.version;
    };
  };
in
{
  inherit releases;
  schemas = pkgs: {
    jellyfin = {
      package = pkgs.callPackage ./schema.nix { };
      directory = "services/jellyfin/schemas/jellyfin";
    };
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
          credentials =
            lib.concatMap (user: lib.optional (user ? passwordFile) user.passwordFile) (
              builtins.attrValues cfg.resources.users
            )
            ++ lib.concatMap (plugin: lib.optional (plugin ? configurationFile) plugin.configurationFile) (
              builtins.attrValues cfg.resources.plugins
            );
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
        schemaFile = (releases pkgs).jellyfin.schemaFile null;
      };
    };
}
