let
  registry = import ../../lib/releases.nix {
    family = "seerr";
    applications.seerr = { };
    discover =
      pkgs: servicePkgs: _:
      pkgs.callPackage ./discovery.nix { inherit (servicePkgs) seerr; };
  };
in
{
  inherit (registry) releases;
  schemas = pkgs: discoveryPkgs: {
    seerr = (registry.schemas pkgs discoveryPkgs).seerr // {
      openapi =
        { source, packageVersion }:
        pkgs.runCommand "seerr-openapi-${packageVersion}"
          { nativeBuildInputs = [ (pkgs.callPackage ../../python { }).schema ]; }
          ''
            mkdir -p "$out"
            for api in ${source}/v*; do
              version=$(basename "$api")
              mkdir "$out/$version"
              apinix-seerr-openapi "$api" "$out/$version/openapi.json"
            done
          '';
    };
  };
  python = {
    root = ./python;
    checkEnv.SEERR_UPSTREAM = "${./upstream/seerr}";
  };
  module =
    { config, lib, ... }:
    let
      cfg = config.apinix.seerr;
    in
    {
      imports = [
        ./provision.nix
        (import ../../lib/service.nix {
          name = "seerr";
          adapter = "seerr";
          versioned = true;
          directory = ./schemas/seerr;
          url = "${lib.removeSuffix "/" cfg.url}/api/v${toString cfg.apiVersion}";
        })
      ];
      options.apinix.seerr.url = lib.mkOption {
        type = lib.types.str;
        default = "http://127.0.0.1:${toString config.services.seerr.port}";
        defaultText = lib.literalExpression ''"http://127.0.0.1:''${toString config.services.seerr.port}"'';
        description = "Seerr server URL, including any base path.";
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
      seerr = import ./tests {
        inherit pkgs module;
        release = (registry.releases servicePkgs).seerr;
      };
    };
}
