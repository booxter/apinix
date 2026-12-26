{
  lib,
  runCommand,
  pkgs,
}:
let
  inherit (import ../versions.nix { inherit lib; }) select;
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
          (select (
            release
            // {
              inherit packageVersion;
              strictVersions = false;
            }
          )).schemaVersion;
    in
    (if result.success then result.value else null) == builtins.elemAt pair 1;
  all = select release;
  partial = select (release // { untestedApis = [ all.defaultApi ]; });
  none = select (release // { untestedApis = all.availableApis; });
  single = select (release // { packageVersion = "2"; });
  missing = select (release // { packageVersion = "missing"; });
  service =
    name: untestedApis:
    import ../module.nix {
      service = name;
      inherit untestedApis;
      family = "servarr";
      schemaDir = release.directory;
      url = "http://127.0.0.1";
      hasApiVersions = true;
    };
  system =
    {
      version,
      sonarrVersion ? "3",
      policy ? { },
      untestedApis ? [ ],
      extra ? { },
    }:
    (import (pkgs.path + "/nixos/lib/eval-config.nix") {
      system = "x86_64-linux";
      modules = [
        (service "radarr" untestedApis)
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
      untestedApis = [ 2 ];
      extra.apiVersion = 2;
    }
  );
  exact = system {
    version = "1";
    policy.strictVersions = true;
  };
  periodic = {
    version = "1";
    policy.reconcileInterval = "15min";
  };
  inherited = system periodic;
  overridden = system (periodic // { extra.reconcileInterval = "1h"; });
  optedOut = system (periodic // { extra.reconcileInterval = null; });
  optedIn = system {
    version = "1";
    extra.reconcileInterval = "5min";
  };
  interval = config: config.systemd.timers.apinix-radarr.timerConfig.OnUnitInactiveSec;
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
assert !(exact.systemd.timers ? apinix-radarr);
assert interval inherited == "15min";
assert !(inherited.systemd.timers ? apinix-sonarr);
assert interval overridden == "1h";
assert interval optedIn == "5min";
assert !(optedOut.systemd.timers ? apinix-radarr);
assert builtins.elem "multi-user.target" optedOut.systemd.services.apinix-radarr.wantedBy;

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
assert single.defaultApi == null;
assert builtins.pathExists (single.schemaFile null);
assert !(builtins.tryEval (single.schemaFile 1)).success;
assert all.defaultApi == 10;
assert partial.defaultApi < all.defaultApi;
assert partial.schemaFile all.defaultApi == all.schemaFile all.defaultApi;
assert !(builtins.tryEval none.defaultApi).success;
assert !(builtins.tryEval (all.schemaFile 99)).success;
assert !(builtins.tryEval missing.defaultApi).success;
runCommand "check-api-versions" { } "touch $out"
