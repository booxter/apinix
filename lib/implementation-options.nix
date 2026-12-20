{ lib }:
fields:
let
  public = lib.filterAttrs (_: field: field.type != "secret") fields;
  # Text fields can also come from runtime credentials.
  private = lib.filterAttrs (
    _: field:
    builtins.elem field.type [
      "secret"
      "string"
      "any"
    ]
  ) fields;
in
{
  fields = {
    type = "object";
    properties = public;
  };
  secretFiles = {
    type = "object";
    properties = lib.mapAttrs (_: _: {
      type = "string";
      pattern = "^/";
    }) private;
  };
}
