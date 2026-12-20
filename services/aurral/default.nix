let
  registry = import ../../lib/releases.nix {
    family = "aurral";
    applications.aurral = { };
    discover = pkgs: _: pkgs.callPackage ./discovery.nix { };
  };
in
{
  inherit (registry) releases;
  schemas = pkgs: discoveryPkgs: {
    aurral =
      let
        base = (registry.schemas pkgs discoveryPkgs).aurral;
      in
      base
      // {
        upstream = base.upstream // {
          openapi = false;
        };
        openapi =
          source:
          pkgs.runCommand "aurral-openapi"
            { nativeBuildInputs = [ (pkgs.callPackage ../../python { }).schema ]; }
            ''
              mkdir "$out"
              apinix-aurral-openapi ${source} "$out/openapi.json"
            '';
      };
  };
  python = {
    root = ./python;
    checkEnv.AURRAL_UPSTREAM = "${./upstream/aurral}";
  };
  module = { config, ... }: {
    imports = [
      (import ../../lib/service.nix {
        name = "aurral";
        adapter = "aurral";
        directory = ./schemas/aurral;
        url = "http://127.0.0.1:${toString config.services.aurral.port}/api";
      })
    ];
  };
  docs = ./docs;
  checks =
    { pkgs, module }:
    pkgs.lib.optionalAttrs pkgs.stdenv.hostPlatform.isLinux {
      aurral = import ./tests { inherit pkgs module; };
    };
}
