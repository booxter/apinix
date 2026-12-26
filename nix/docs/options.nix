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
    name: packageVersion: version:
    let
      system = import (pkgs.path + "/nixos/lib/eval-config.nix") {
        system = "x86_64-linux";
        modules = [
          module
          # Only version metadata is needed to evaluate the option types.
          {
            services.${name}.package = pkgs.emptyDirectory // {
              version = packageVersion;
            };
          }
          (lib.optionalAttrs (version != null) { services.${name}.apinix.apiVersion = version; })
        ];
      };
    in
    (pkgs.nixosOptionsDoc {
      options.services.${name}.apinix = system.options.services.${name}.apinix;
    }).optionsNix;

  describe =
    name: meta: packageVersion:
    let
      release = meta.select packageVersion;
    in
    map (version: {
      inherit name version;
      inherit packageVersion;
      inherit (meta) family;
      tested = builtins.elem version release.testedApis;
      defaultVersion = if release.testedApis == [ ] then null else release.defaultApi;
      schema = builtins.fromJSON (builtins.readFile (release.schemaFile version));
      options = evaluate name packageVersion version;
    }) release.availableApis;
in
builtins.mapAttrs describe releases
