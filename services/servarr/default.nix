{ lib, ... }:
{
  imports = lib.mapAttrsToList (import ./module.nix) (import ./applications.nix);
}
