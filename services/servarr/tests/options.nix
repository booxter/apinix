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

  checkProviders =
    resource: definition:
    let
      option = import ../../../lib/collection-option.nix { inherit lib; } resource definition;
      entry =
        implementation: types:
        let
          public = lib.filterAttrs (_: type: type != "secret") types;
          private = lib.filterAttrs (_: type: type == "secret") types;
          value =
            _: type:
            if type == "array" then
              [ "example" ]
            else if type == "any" then
              "example"
            else
              builtins.head (values {
                inherit type;
              });
        in
        {
          inherit implementation;
          fields = lib.mapAttrs value public;
          secretFiles = lib.mapAttrs (_: _: "/run/secret") private;
        };
      entries = lib.mapAttrs entry definition.implementations;
    in
    entries != { } && evaluateOption option entries == entries;

  checkSchema =
    file:
    let
      model = builtins.fromJSON (builtins.readFile file);
      providers = lib.filterAttrs (_: r: r.kind or null == "provider") model.resources;
    in
    lib.all lib.id (lib.mapAttrsToList checkProviders providers)
    && builtins.all checkSection (
      builtins.attrValues model.sections ++ builtins.attrValues model.resources
    );

  schemas = builtins.filter (lib.hasSuffix ".json") (lib.filesystem.listFilesRecursive ../schemas);

in
assert builtins.all checkSchema schemas;
runCommand "check-servarr-options" { } "touch $out"
