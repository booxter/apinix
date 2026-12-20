{ lib }:
fields:
let
  property =
    _: type:
    {
      inherit type;
    }
    // lib.optionalAttrs (type == "array") {
      items.type = "any";
    };
  public = lib.filterAttrs (_: type: type != "secret") fields;
  # Some providers label API keys as ordinary text. Users can always
  # supply textual values through a runtime credential instead.
  private = lib.filterAttrs (
    _: type:
    builtins.elem type [
      "secret"
      "string"
      "any"
    ]
  ) fields;
in
{
  fields = {
    type = "object";
    properties = lib.mapAttrs property public;
  };
  secretFiles = {
    type = "object";
    properties = lib.mapAttrs (_: _: {
      type = "string";
      pattern = "^/";
    }) private;
  };
}
