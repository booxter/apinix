{ lib, defaults }:
{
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
}
