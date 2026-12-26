let
  registry = import ../../nix/releases/registry.nix {
    family = "audiobookshelf";
    discover =
      pkgs: servicePkgs: _:
      pkgs.callPackage ./discovery.nix { inherit (servicePkgs) audiobookshelf; };
  };
in
{
  inherit (registry) releases schemas;
  python = {
    root = ./python;
    checkEnv.AUDIOBOOKSHELF_UPSTREAM = "${./upstream/audiobookshelf}";
  };
  module = { config, ... }: {
    imports = [
      (import ../../lib/provision.nix {
        service = "audiobookshelf";
        isAdmin = admin: !(admin ? type) && admin.isActive or true;
        directories = server: [ server.dataDir ];
        workingDirectory = server: "/var/lib/${server.dataDir}";
        serverArgs = server: [ (toString server.port) ];
      })
      (import ../../lib/module.nix {
        service = "audiobookshelf";
        schemaDir = ./schemas/audiobookshelf;
        url = "http://127.0.0.1:${toString config.services.audiobookshelf.port}";
      })
    ];
  };
  docs = ./docs;
  standaloneExamples = [
    ./docs/examples/provision.nix
    ./docs/examples/openid.nix
  ];
  checks =
    {
      pkgs,
      module,
      servicePkgs ? pkgs,
      ...
    }:
    pkgs.lib.optionalAttrs pkgs.stdenv.hostPlatform.isLinux {
      audiobookshelf = import ./tests {
        inherit pkgs module;
        release = (registry.releases servicePkgs).audiobookshelf;
      };
      audiobookshelf-provision = import ./tests/provision.nix { inherit pkgs module; };
    };
}
