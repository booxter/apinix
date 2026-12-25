{ pkgs, schemas }:
let
  configured = pkgs.lib.filterAttrs (_: schema: schema ? translate) schemas;
  checkOptions = import ../../lib/tests/schema.nix { inherit (pkgs) lib; };
  checkSchema =
    schema:
    let
      directory = ../../. + "/${schema.directory}";
      versions = import ../../lib/package-versions.nix { inherit (pkgs) lib; } directory;
      compare = version: ''
        diff -ru ${directory}/${version} ${
          schema.translate version (../../. + "/${schema.upstream.directory}")
        }/${version}
      '';
    in
    assert pkgs.lib.assertMsg (
      versions == schema.versions
    ) "Upstream and schema releases differ for ${schema.name}";
    assert checkOptions directory;
    pkgs.lib.concatMapStringsSep "\n" compare versions;
in
pkgs.runCommand "check-schemas" { } ''
  ${pkgs.lib.concatMapStringsSep "\n" checkSchema (builtins.attrValues configured)}
  touch "$out"
''
