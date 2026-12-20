{ lib }:
fields:
let
  public = lib.filterAttrs (_: field: field.type != "secret") fields;
  # Some providers label API keys as ordinary text. Users can always
  # supply textual values through a runtime credential instead.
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
