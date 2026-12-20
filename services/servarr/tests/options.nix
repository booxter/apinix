{
  lib,
  runCommand,
}:
let
  evaluateOption = import ../../../lib/tests/evaluate.nix { inherit lib; };
  sample = import ../../../lib/tests/sample.nix;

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
        // lib.optionalAttrs (definition.kind == "provider") {
          secretFiles = lib.mapAttrs (_: _: "/run/secret") private;
        };
      rejectsKey =
        implementation: fields:
        let
          invalid = evaluateOption option {
            test = {
              inherit implementation;
              fields.apiKey = "inline";
            };
          };
        in
        !(fields ? apiKey) || !(builtins.tryEval (builtins.deepSeq invalid true)).success;
      templates = lib.mapAttrs entry definition.implementations;
      entries =
        if definition.kind == "specifications" then
          {
            sample.specifications = templates;
          }
        else
          templates;
    in
    templates != { }
    && evaluateOption option entries == entries
    && lib.all lib.id (lib.mapAttrsToList rejectsKey definition.implementations);

  checkSchema =
    file:
    let
      model = builtins.fromJSON (builtins.readFile file);
      templated = lib.filterAttrs (
        _: r:
        builtins.elem (r.kind or null) [
          "provider"
          "specifications"
        ]
      ) model.resources;
    in
    lib.all lib.id (lib.mapAttrsToList checkImplementations templated);

  schemas = builtins.filter (lib.hasSuffix ".json") (lib.filesystem.listFilesRecursive ../schemas);

in
assert builtins.all checkSchema schemas;
runCommand "check-servarr-options" { } "touch $out"
