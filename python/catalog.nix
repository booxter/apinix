# Use the release registry's API policy, including explicitly untested versions.
{ lib, pkgs }:
family:
let
  describe =
    _: release:
    let
      packages = (import ../lib/versions.nix { inherit lib; }).list release.directory;
      version =
        packageVersion:
        let
          selected = release.select packageVersion;
        in
        {
          available = selected.availableApis;
          tested = selected.testedApis;
          default = if selected.testedApis == [ ] then null else selected.defaultApi;
        };
    in
    {
      inherit (release) family;
      packageVersion = lib.last packages;
      releases = lib.genAttrs packages version;
    };
in
lib.mapAttrs describe (family.releases pkgs)
