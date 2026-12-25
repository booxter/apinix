let
  registry = import ../../nix/releases/registry.nix {
    family = "seerr";
    applications.seerr = { };
    discover =
      pkgs: servicePkgs: _:
      pkgs.callPackage ./discovery.nix { inherit (servicePkgs) seerr; };
  };
in
{
  inherit (registry) releases schemas;
  python = {
    root = ./python;
    checkEnv.SEERR_UPSTREAM = "${./upstream/seerr}";
  };
  module =
    { config, lib, ... }:
    let
      cfg = config.services.seerr.apinix;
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
      options.services.seerr.apinix.url = lib.mkOption {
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
