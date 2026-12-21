{ lib, options, ... }:
let
  services = lib.filterAttrs (_: service: service ? strictVersions) options.apinix;
in
{
  apinix = lib.mapAttrs (_: _: { strictVersions = lib.mkForce true; }) services;
}
