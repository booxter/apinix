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
  matches =
    pair:
    let
      packageVersion = builtins.head pair;
      result =
        builtins.tryEval
          (versions (
            release
            // {
              inherit packageVersion;
              strict = false;
            }
          )).schemaVersion;
    in
    (if result.success then result.value else null) == builtins.elemAt pair 1;
  all = versions release;
  partial = versions (release // { untested = [ all.default ]; });
  none = versions (release // { untested = all.available; });
  single = versions (release // { packageVersion = "2"; });
  missing = versions (release // { packageVersion = "missing"; });
  service =
    name: untested:
    import ../service.nix {
      inherit name untested;
      adapter = "servarr";
      inherit (release) directory;
      url = "http://127.0.0.1";
      versioned = true;
    };
  system =
    {
      version,
      sonarrVersion ? "3",
      policy ? { },
      untested ? [ ],
      extra ? { },
    }:
    (import (pkgs.path + "/nixos/lib/eval-config.nix") {
      system = "x86_64-linux";
      modules = [
        (service "radarr" untested)
        (service "sonarr" [ ])
        {
          system.stateVersion = lib.trivial.release;
          _module.args.apinixRuntimes.servarr = pkgs.hello;
          apinix = policy;
          services.radarr = {
            enable = true;
            package = pkgs.emptyDirectory // lib.optionalAttrs (version != null) { inherit version; };
            apinix = {
              enable = true;
              apiKeyFile = "/run/radarr.key";
            }
            // extra;
          };
          services.sonarr = {
            package = pkgs.emptyDirectory // {
              version = sonarrVersion;
            };
            apinix.settings.ui.renamed = true;
          };
        }
      ];
    }).config;
  evaluate = version: extra: (system { inherit version extra; }).services;
  fallback = system { version = "1.5"; };
  silent = {
    version = "1.5";
    policy.warnOnVersionFallback = false;
  };
  quiet = system silent;
  localFallback = system {
    version = "1.5";
    sonarrVersion = "3.5";
    policy.strictVersions = true;
    extra = {
      strictVersions = false;
      warnOnVersionFallback = false;
    };
  };
  localStrict = system {
    version = "1.5";
    sonarrVersion = "3.5";
    extra.strictVersions = true;
  };
  localWarning = system (silent // { extra.warnOnVersionFallback = true; });
  explicitUntested = system (
    silent
    // {
      untested = [ 2 ];
      extra.apiVersion = 2;
    }
  );
  exact = system {
    version = "1";
    policy.strictVersions = true;
  };
  rejectsFallback =
    policy:
    !(builtins.tryEval
      (system {
        version = "1.5";
        policy = policy // {
          strictVersions = true;
        };
      }).services.radarr.apinix.apiVersion
    ).success;
  fallbackWarnings = config: builtins.filter (lib.hasInfix "Apinix has no schema") config.warnings;
  mixed = evaluate "1" { settings.ui.modern = true; };
  explicit = evaluate "1" {
    apiVersion = 2;
    settings.ui.legacy = true;
  };
  accepts =
    version: extra:
    (builtins.tryEval (builtins.deepSeq (evaluate version extra).radarr.apinix.settings true)).success;
in
assert builtins.all matches (builtins.fromJSON (builtins.readFile ./version-selection.json));
assert mixed.radarr.apinix.settings.ui.modern && mixed.radarr.apinix.apiVersion == 10;
assert mixed.sonarr.apinix.settings.ui.renamed && mixed.sonarr.apinix.apiVersion == 2;
assert explicit.radarr.apinix.settings.ui.legacy;
assert !(accepts "3" { settings.ui.modern = true; });
assert !(accepts "3" { apiVersion = 10; });
assert !fallback.apinix.strictVersions;
assert fallback.services.radarr.apinix.apiVersion == 10;
assert lib.any (
  message: lib.hasInfix "Radarr 1.5" message && lib.hasInfix "schema for 1." message
) (fallbackWarnings fallback);
assert fallbackWarnings exact == [ ];
assert quiet.services.radarr.apinix.apiVersion == fallback.services.radarr.apinix.apiVersion;
assert fallbackWarnings quiet == [ ];
assert
  localFallback.services.radarr.apinix.apiVersion == fallback.services.radarr.apinix.apiVersion;
assert fallbackWarnings localFallback == [ ];
assert localFallback.services.sonarr.apinix.warnOnVersionFallback;
assert !(builtins.tryEval localFallback.services.sonarr.apinix.apiVersion).success;
assert !(builtins.tryEval localStrict.services.radarr.apinix.apiVersion).success;
assert localStrict.services.sonarr.apinix.settings.ui.renamed;
assert fallbackWarnings localWarning == fallbackWarnings fallback;
assert !localWarning.services.sonarr.apinix.warnOnVersionFallback;
assert fallbackWarnings explicitUntested == [ ];
assert lib.any (lib.hasInfix "no integration test for Radarr 1 API v2") explicitUntested.warnings;
assert exact.services.radarr.apinix.apiVersion == 10;
assert (evaluate "4" { settings.ui.renamed = true; }).radarr.apinix.settings.ui.renamed;
assert !(accepts "1.5" { settings.ui.renamed = true; });
assert !(accepts "1.5" { apiVersion = 99; });
assert !(accepts "0" { });
assert !(accepts null { });
assert !(accepts "" { });
assert rejectsFallback { };
assert rejectsFallback silent.policy;
assert (evaluate "0" { }).sonarr.apinix.settings.ui.renamed;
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
