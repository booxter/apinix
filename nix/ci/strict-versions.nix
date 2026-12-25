{ lib, options, ... }:
let
  services = lib.filterAttrs (_: service: service ? apinix.strictVersions) options.services;
in
{
  services = lib.mapAttrs (_: _: { apinix.strictVersions = lib.mkForce true; }) services;
}
