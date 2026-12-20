{
  lib,
  runCommand,
}:
let
  evaluateOption = import ../../../lib/tests/evaluate.nix { inherit lib; };
  evaluateSection =
    section: evaluateOption (import ../../../lib/options.nix { inherit lib; } section.settings);
  values = import ../../../lib/tests/values.nix;
  sample =
    field:
    if field == true || field == { } then
      "sample"
    else if field.type == "any" then
      "example"
    else if field.pattern or null == "^/" then
      "/run/secret"
    else if field.type == "array" then
      [ (sample field.items) ]
    else if field.type == "object" && field ? properties then
      builtins.mapAttrs (_: sample) field.properties
    else if field.type == "object" then
      { example = sample field.additionalProperties; }
    else
      builtins.head (values field);

  checkSection =
    section:
    let
      settings = sample section.settings;
    in
    evaluateSection section settings == settings;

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
    lib.all lib.id (lib.mapAttrsToList checkImplementations templated)
    && builtins.all checkSection (
      builtins.attrValues model.sections ++ builtins.attrValues model.resources
    );

  schemas = builtins.filter (lib.hasSuffix ".json") (lib.filesystem.listFilesRecursive ../schemas);

in
assert builtins.all checkSchema schemas;
runCommand "check-servarr-options" { } "touch $out"
