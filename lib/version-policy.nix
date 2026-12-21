{ lib, ... }:
{
  options.apinix.strictVersions = lib.mkOption {
    type = lib.types.bool;
    default = false;
    description = ''
      Require an exact schema match for every managed service package.
      By default, Apinix warns and uses the nearest older schema when available.
    '';
  };
}
