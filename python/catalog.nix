# Use the release registry's API policy, including explicitly untested versions.
{ lib, pkgs }:
family:
let
  describe =
    name: release:
    let
      directory = ../services + "/${release.family}/schemas/${name}";
      packages = import ../lib/package-versions.nix { inherit lib; } directory;
      version =
        packageVersion:
        let
          selected = release.select packageVersion;
        in
        {
          inherit (selected) available tested;
          default = if selected.tested == [ ] then null else selected.default;
        };
    in
    {
      inherit (release) family;
      packageVersion = lib.last packages;
      releases = lib.genAttrs packages version;
    };
in
lib.mapAttrs describe (family.releases pkgs)
