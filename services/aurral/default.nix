let
  registry = import ../../nix/releases/registry.nix {
    original = false;
    family = "aurral";
    applications.aurral = { };
    discover =
      pkgs: servicePkgs: _:
      pkgs.callPackage ./discovery.nix {
        inherit (servicePkgs) aurral aurralPlugins;
      };
  };
in
{
  inherit (registry) releases schemas;
  python = {
    root = ./python;
    checkEnv.AURRAL_UPSTREAM = "${./upstream/aurral}";
  };
  module = { config, lib, ... }: {
    imports = [
      (import ../../lib/provision.nix {
        service = "aurral";
        validAdmin = admin: admin.role or null == "admin" && admin.status or "active" == "active";
        environment =
          server:
          server.environment
          // {
            AURRAL_DATA_DIR = server.dataDir;
            PORT = toString server.port;
          };
        directories = server: lib.optional (server.dataDir == "/var/lib/aurral") "aurral";
      })
      (import ../../lib/service.nix {
        name = "aurral";
        adapter = "aurral";
        directory = ./schemas/aurral;
        url = "http://127.0.0.1:${toString config.services.aurral.port}/api";
      })
    ];
    config =
      lib.mkIf
        (
          config.services.aurral.apinix.enable
          && config.services.aurral.apinix.provision.administrator != null
          && config.services.aurral.environmentFile != null
        )
        {
          systemd.services.apinix-aurral-setup.serviceConfig.EnvironmentFile =
            config.services.aurral.environmentFile;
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
      aurral = import ./tests { inherit pkgs module; };
      aurral-provision = import ./tests/provision.nix { inherit pkgs module servicePkgs; };
    };
}
