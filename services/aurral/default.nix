let
  routers = {
    express = [
      "backend/routes/settings/handlers/general.js"
      "backend/routes/settings/handlers/general.ts"
    ];
    hono = [ "backend/routes/api.ts" ];
  };
  registry = import ../../lib/releases.nix {
    family = "aurral";
    implementations = builtins.attrNames routers;
    applications.aurral = { };
    discover =
      pkgs: servicePkgs: _:
      pkgs.callPackage ./discovery.nix {
        inherit routers;
        inherit (servicePkgs) aurral;
        aurralPlugins = servicePkgs.aurralPlugins or { };
      };
  };
in
{
  inherit (registry) releases implementations;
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
          { source, packageVersion }:
          pkgs.runCommand "aurral-openapi-${packageVersion}"
            { nativeBuildInputs = [ (pkgs.callPackage ../../python { }).schema ]; }
            ''
              mkdir "$out"
              apinix-aurral-openapi ${source} "$out/openapi.json" --version ${packageVersion} \
                --implementation ${base.implementation packageVersion}
            '';
      };
  };
  python = {
    root = ./python;
    checkEnv.APINIX_RELEASES = "${../../nix/releases.json}";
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
          config.apinix.aurral.enable
          && config.apinix.aurral.provision.administrator != null
          && config.services.aurral.environmentFile != null
        )
        {
          systemd.services.apinix-aurral-setup.serviceConfig.EnvironmentFile =
            config.services.aurral.environmentFile;
        };
  };
  docs = ./docs;
  standaloneExamples = [ ./docs/examples/provision.nix ];
  # This release's inbox test uses a concert that expired in November 2026.
  skipPackageChecks.aurral = [ "2.12.0" ];
  checks =
    {
      pkgs,
      module,
      servicePkgs ? pkgs,
      ...
    }:
    let
      release = (registry.releases servicePkgs).aurral;
      schema = builtins.fromJSON (builtins.readFile (release.schemaFile null));
    in
    pkgs.lib.optionalAttrs pkgs.stdenv.hostPlatform.isLinux (
      {
        aurral = import ./tests {
          inherit pkgs module;
          inherit (release) implementation;
          inherit (schema) sections;
        };
      }
      // pkgs.lib.optionalAttrs (schema.resources ? users) {
        aurral-provision = import ./tests/provision.nix {
          inherit pkgs module servicePkgs;
          inherit (schema) resources;
        };
      }
    );
}
