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
  evaluate =
    version: extra:
    (import (pkgs.path + "/nixos/lib/eval-config.nix") {
      system = "x86_64-linux";
      modules = [
        (service "radarr")
        (service "sonarr")
        {
          services.radarr.package = pkgs.emptyDirectory // {
            inherit version;
          };
          services.sonarr.package = pkgs.emptyDirectory // {
            version = "3";
          };
          apinix.sonarr.settings.ui.renamed = true;
          apinix.radarr = extra;
        }
      ];
    }).config.apinix;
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
assert !(accepts "unknown" { });
assert (evaluate "unknown" { }).sonarr.settings.ui.renamed;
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
