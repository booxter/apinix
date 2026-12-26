{ lib }:
let
  withDefaults = defaults: {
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
    key = toString ./version-options.nix;
    options.apinix = withDefaults {
      strictVersions = false;
      warnOnVersionFallback = true;
    };
  };
  forService = withDefaults;
}
