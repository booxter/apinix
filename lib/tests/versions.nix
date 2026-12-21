{
  lib,
  runCommand,
  pkgs,
}:
let
  versions = import ../versions.nix { inherit lib; };
  release = {
    directory = ./fixtures/example;
    packageVersion = "1";
  };
  all = versions release;
  partial = versions (release // { untested = [ all.default ]; });
  none = versions (release // { untested = all.available; });
  single = versions (release // { packageVersion = "2"; });
  missing = versions (release // { packageVersion = "missing"; });
  service =
    name:
    import ../service.nix {
      inherit name;
      adapter = "servarr";
      inherit (release) directory;
      url = "http://127.0.0.1";
      versioned = true;
    };
  system =
    {
      version,
      strict ? false,
      extra ? { },
    }:
    (import (pkgs.path + "/nixos/lib/eval-config.nix") {
      system = "x86_64-linux";
      modules = [
        (service "radarr")
        (service "sonarr")
        {
          system.stateVersion = lib.trivial.release;
          _module.args.apinixRuntimes.servarr = pkgs.hello;
          services.radarr = {
            enable = true;
            package = pkgs.emptyDirectory // lib.optionalAttrs (version != null) { inherit version; };
          };
          services.sonarr.package = pkgs.emptyDirectory // {
            version = "3";
          };
          apinix = lib.optionalAttrs strict { strictVersions = true; } // {
            sonarr.settings.ui.renamed = true;
            radarr = {
              enable = true;
              apiKeyFile = "/run/radarr.key";
            }
            // extra;
          };
        }
      ];
    }).config;
  evaluate = version: extra: (system { inherit version extra; }).apinix;
  fallback = system { version = "1.5"; };
  exact = system {
    version = "1";
    strict = true;
  };
  fallbackWarnings = config: builtins.filter (lib.hasInfix "Apinix has no schema") config.warnings;
  mixed = evaluate "1" { settings.ui.modern = true; };
  explicit = evaluate "1" {
    apiVersion = 2;
    settings.ui.legacy = true;
  };
  accepts =
    version: extra:
    (builtins.tryEval (builtins.deepSeq (evaluate version extra).radarr.settings true)).success;
in
assert mixed.radarr.settings.ui.modern && mixed.radarr.apiVersion == 10;
assert mixed.sonarr.settings.ui.renamed && mixed.sonarr.apiVersion == 2;
assert explicit.radarr.settings.ui.legacy;
assert !(accepts "3" { settings.ui.modern = true; });
assert !(accepts "3" { apiVersion = 10; });
assert !fallback.apinix.strictVersions;
assert fallback.apinix.radarr.apiVersion == 10;
assert lib.any (
  message: lib.hasInfix "Radarr 1.5" message && lib.hasInfix "schema for 1." message
) (fallbackWarnings fallback);
assert fallbackWarnings exact == [ ];
assert exact.apinix.radarr.apiVersion == 10;
assert (evaluate "4" { settings.ui.renamed = true; }).radarr.settings.ui.renamed;
assert !(accepts "1.5" { settings.ui.renamed = true; });
assert !(accepts "1.5" { apiVersion = 99; });
assert !(accepts "0" { });
assert !(accepts null { });
assert !(accepts "" { });
assert
  !(builtins.tryEval
    (system {
      version = "1.5";
      strict = true;
    }).apinix.radarr.apiVersion
  ).success;
assert (evaluate "0" { }).sonarr.settings.ui.renamed;
assert single.default == null;
assert builtins.pathExists (single.schemaFile null);
assert !(builtins.tryEval (single.schemaFile 1)).success;
assert all.default == 10;
assert partial.default < all.default;
assert partial.schemaFile all.default == all.schemaFile all.default;
assert !(builtins.tryEval none.default).success;
assert !(builtins.tryEval (all.schemaFile 99)).success;
assert !(builtins.tryEval missing.default).success;
runCommand "check-api-versions" { } "touch $out"
