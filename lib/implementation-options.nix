{ lib }:
fields:
let
  fileOnly = lib.filterAttrs (_: field: field.type == "secret") fields;
  optionalFiles = lib.filterAttrs (_: field: field.type == "string" || field.type == "any") fields;
in
{
  inherit fileOnly optionalFiles;
  fields = {
    type = "object";
    properties = removeAttrs fields (builtins.attrNames fileOnly);
  };
  secretFiles = {
    type = "object";
    properties = lib.mapAttrs (_: _: {
      type = "string";
      pattern = "^/";
    }) (fileOnly // optionalFiles);
  };
}
