# This entry point runs in the checkout. Only the selected releases become
# dependencies of the update command, even when the inventory is large.
{
  action,
  service ? "",
  version ? "",
  rev ? "",
}:
let
  flake = builtins.getFlake (toString ../.);
  pkgs = flake.inputs.nixpkgs.legacyPackages.${builtins.currentSystem};
  inherit (pkgs) lib;
  linux =
    if pkgs.stdenv.hostPlatform.isDarwin then
      flake.inputs.nixpkgs.legacyPackages.x86_64-linux
    else
      pkgs;
  sources = import ./release-pins.nix { pkgs = linux; };
  catalog = import ../services;
  all = lib.concatMapAttrs (_: family: family.schemas pkgs linux) catalog.all;
  selected =
    if service == "" then
      all
    else
      { ${service} = all.${service} or (throw "Unknown application ${service}"); };

  select =
    name: schema:
    let
      pin =
        if rev != "" then
          sources.resolve rev
        else if version != "" then
          sources.pins.${name}.${version} or (throw "No pin for ${name} ${version}")
        else
          sources.current;
      servicePkgs = sources.packages pin;
      capture = schema.upstream.capture servicePkgs;
      compatibility = capture.compatibility or { };
      packageVersion = servicePkgs.${name}.version;
    in
    if action == "update-schemas" then
      assert lib.assertMsg (
        version == "" || builtins.elem version schema.versions
      ) "No capture for ${name} ${version}";
      schema
      // {
        versions = builtins.filter (v: version == "" || v == version) schema.versions;
      }
    else
      assert lib.assertMsg (
        version == "" || packageVersion == version
      ) "Expected ${name} ${version}, found ${packageVersion} at ${pin.rev}";
      schema
      // {
        inherit packageVersion;
        pin =
          builtins.intersectAttrs sources.current pin
          // lib.optionalAttrs (compatibility != { }) {
            inherit compatibility;
          };
        upstream = schema.upstream // {
          package = capture;
        };
      };
in
import ./update-schemas.nix {
  inherit pkgs;
  schemas = lib.mapAttrs select selected;
} action
