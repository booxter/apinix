let
  registry = import ../../lib/releases.nix {
    family = "audiobookshelf";
    applications.audiobookshelf = { };
    discover =
      pkgs: servicePkgs: _:
      pkgs.callPackage ./discovery.nix { inherit (servicePkgs) audiobookshelf; };
  };
in
{
  inherit (registry) releases;
  schemas = pkgs: discoveryPkgs: {
    audiobookshelf = (registry.schemas pkgs discoveryPkgs).audiobookshelf // {
      openapi =
        { source, packageVersion }:
        pkgs.runCommand "audiobookshelf-openapi-${packageVersion}"
          { nativeBuildInputs = [ (pkgs.callPackage ../../python { }).schema ]; }
          ''
            mkdir "$out"
            apinix-audiobookshelf-openapi ${source} "$out/openapi.json"
          '';
    };
  };
  python = {
    root = ./python;
    checkEnv.AUDIOBOOKSHELF_UPSTREAM = "${./upstream/audiobookshelf}";
  };
  module = { config, ... }: {
    imports = [
      (import ../../lib/provision.nix {
        service = "audiobookshelf";
        validAdmin = admin: !(admin ? type) && admin.isActive or true;
        directories = server: [ server.dataDir ];
        workingDirectory = server: "/var/lib/${server.dataDir}";
        arguments = server: [ (toString server.port) ];
      })
      (import ../../lib/service.nix {
        name = "audiobookshelf";
        adapter = "audiobookshelf";
        directory = ./schemas/audiobookshelf;
        url = "http://127.0.0.1:${toString config.services.audiobookshelf.port}";
      })
    ];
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
      audiobookshelf = import ./tests {
        inherit pkgs module;
        release = (registry.releases servicePkgs).audiobookshelf;
      };
      audiobookshelf-provision = import ./tests/provision.nix { inherit pkgs module; };
    };
}
