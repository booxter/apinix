{
  pkgs,
  module,
  services,
}:
let
  inherit (pkgs) lib;
  releases = lib.concatMapAttrs (_: family: family.releases pkgs) services;

  # Select the API before asking NixOS for the submodule options. This
  # evaluates the Linux module even when the site is built on Darwin.
  evaluate =
    name: version:
    let
      system = import (pkgs.path + "/nixos/lib/eval-config.nix") {
        system = "x86_64-linux";
        modules = [
          module
          (lib.optionalAttrs (version != null) { apinix.${name}.apiVersion = version; })
        ];
      };
    in
    (pkgs.nixosOptionsDoc {
      options.apinix.${name} = system.options.apinix.${name};
    }).optionsNix;

  describe =
    name: release:
    map (version: {
      inherit name version;
      inherit (release) family;
      openapi = release.openapiFile version;
      tested = builtins.elem version release.tested;
      defaultVersion = if release.tested == [ ] then null else release.default;
      schema = builtins.fromJSON (builtins.readFile (release.schemaFile version));
      options = evaluate name version;
    }) release.available;
in
builtins.mapAttrs describe releases
