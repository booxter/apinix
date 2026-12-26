{ lib }:
let
  withDefaults = defaults: {
    reconcileInterval = lib.mkOption {
      type = lib.types.nullOr lib.types.nonEmptyStr;
      default = defaults.reconcileInterval;
      example = "15min";
      description = ''
        Systemd time span to wait after reconciliation finishes before running
        again. Set to null to disable periodic reconciliation.
      '';
    };

    strictVersions = lib.mkOption {
      type = lib.types.bool;
      default = defaults.strictVersions;
      description = "Require an exact schema match for the service package.";
    };

    warnOnVersionFallback = lib.mkOption {
      type = lib.types.bool;
      default = defaults.warnOnVersionFallback;
      description = "Warn when Apinix uses an older schema for a service package.";
    };
  };
in
{
  # Every service imports the same global options. Register them only once.
  global = {
    key = toString ./shared-options.nix;
    options.apinix = withDefaults {
      reconcileInterval = null;
      strictVersions = false;
      warnOnVersionFallback = true;
    };
  };
  forService = withDefaults;
}
