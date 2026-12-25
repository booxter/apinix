{
  lib,
  module,
  pkgs,
  runCommand,
}:
let
  evaluateOption = import ../../../lib/tests/evaluate.nix { inherit lib; };
  sample = import ../../../lib/tests/sample.nix;

  # Partial updates can omit the implementation, bypassing its field types.
  acceptsPartial =
    fields:
    let
      system = import (pkgs.path + "/nixos/lib/eval-config.nix") {
        system = "x86_64-linux";
        modules = [
          module
          { services.prowlarr.apinix.resources.indexer.sample = { inherit fields; }; }
        ];
      };
    in
    (builtins.tryEval (builtins.deepSeq system.config.services.prowlarr.apinix.resources true)).success;

  checkImplementations =
    resource: definition:
    let
      option = import ../../../lib/collection-option.nix { inherit lib; } resource definition;
      entry =
        implementation: fields:
        let
          public = lib.filterAttrs (_: field: field.type != "secret") fields;
          private = lib.filterAttrs (_: field: field.type == "secret") fields;
        in
        {
          inherit implementation;
          fields = lib.mapAttrs (_: sample) public;
        }
        // lib.optionalAttrs (definition.variant ? secrets) {
          secretFiles = lib.mapAttrs (_: _: "/run/secret") private;
        };
      rejectsInline =
        key:
        let
          invalid = evaluateOption option { test.fields.${key} = "inline"; };
        in
        !(builtins.tryEval (builtins.deepSeq invalid true)).success;
      secrets = lib.concatMapAttrs (
        _: fields: lib.filterAttrs (_: field: field.type == "secret") fields
      ) definition.implementations;
      templates = lib.mapAttrs entry definition.implementations;
      entries =
        if definition.variant ? group then
          {
            sample.specifications = templates;
          }
        else
          templates;
    in
    templates != { }
    && evaluateOption option entries == entries
    && lib.all rejectsInline (builtins.attrNames secrets);

  checkSchema =
    file:
    let
      model = builtins.fromJSON (builtins.readFile file);
      templated = lib.filterAttrs (_: r: r ? variant) model.resources;
    in
    lib.all lib.id (lib.mapAttrsToList checkImplementations templated);

  schemas = builtins.filter (lib.hasSuffix ".json") (lib.filesystem.listFilesRecursive ../schemas);

in
assert acceptsPartial { port = 1234; };
assert !(acceptsPartial { password = "inline"; });
assert builtins.all checkSchema schemas;
runCommand "check-servarr-options" { } "touch $out"
