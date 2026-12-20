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

  checkSchema =
    file:
    let
      model = builtins.fromJSON (builtins.readFile file);
    in
    builtins.all checkSection (
      builtins.attrValues model.sections ++ builtins.attrValues model.resources
    );

  schemas = builtins.filter (lib.hasSuffix ".json") (lib.filesystem.listFilesRecursive ../schemas);

in
assert builtins.all checkSchema schemas;
runCommand "check-servarr-options" { } "touch $out"
