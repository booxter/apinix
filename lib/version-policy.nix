{ lib, ... }:
{
  options.apinix = import ./version-options.nix {
    inherit lib;
    defaults = {
      strictVersions = false;
      warnOnVersionFallback = true;
    };
  };
}
