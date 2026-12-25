{ pkgs }:
let
  pins = builtins.fromJSON (builtins.readFile ../releases.json);
  locked = (builtins.fromJSON (builtins.readFile ../../flake.lock)).nodes.nixpkgs.locked;
  current = { inherit (locked) url rev narHash; };

  github = {
    type = "github";
    owner = "NixOS";
    repo = "nixpkgs";
  };
  fetch =
    pin:
    if pin ? url then
      builtins.fetchTree {
        type = "tarball";
        inherit (pin) url narHash;
      }
    else
      builtins.fetchTree (github // pin);
  packages =
    release:
    let
      pin = builtins.intersectAttrs current release;
    in
    if pin == current then pkgs else import (fetch pin) { inherit (pkgs.stdenv.hostPlatform) system; };
in
{
  inherit pins current packages;
  resolve =
    rev:
    let
      source = builtins.fetchTree (github // { inherit rev; });
    in
    {
      inherit (source) rev narHash;
    };

  forRelease =
    name: version:
    let
      pin = pins.${name}.${version} or (throw "Missing nixpkgs pin for ${name} ${version}");
      servicePkgs = packages pin;
    in
    assert pkgs.lib.assertMsg (
      servicePkgs.${name}.version == version
    ) "Expected ${name} ${version} at ${pin.rev}, found ${servicePkgs.${name}.version}";
    servicePkgs;
}
