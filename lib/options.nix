{ lib }:
schema:
let
  fieldType =
    field:
    if field ? enum then
      lib.types.enum field.enum
    else if field.type == "boolean" then
      lib.types.bool
    else if field.type == "integer" && field.format or null == "int32" then
      lib.types.ints.s32
    else if field.type == "object" && field ? properties then
      lib.types.submodule { options = lib.mapAttrs option field.properties; }
    else if
      field.type == "object" && (field.additionalProperties == true || field.additionalProperties == { })
    then
      lib.types.attrsOf lib.types.anything
    else if field.type == "object" then
      lib.types.attrsOf (fieldType field.additionalProperties)
    else if field.type == "array" then
      lib.types.listOf (fieldType field.items)
    else if field.type == "number" then
      lib.types.number
    else if field.type == "string" then
      lib.types.str
    else
      throw "Unsupported Apinix field: ${builtins.toJSON field}";

  # Submodule defaults inside arrays also mean "leave unmanaged".
  declared =
    value:
    if builtins.isList value then
      map declared value
    else if builtins.isAttrs value then
      lib.mapAttrs (_: declared) (lib.filterAttrs (_: item: item != null) value)
    else
      value;

  option =
    name: field:
    lib.mkOption {
      type = lib.types.nullOr (fieldType field);
      default = null;
      description = field.description or "Manage the ``${name}`` setting.";
    };
in
lib.mkOption {
  type = lib.types.submodule {
    options = lib.mapAttrs option schema.properties;
  };
  default = { };
  # Only null means unmanaged. Empty strings, zero and false are explicit.
  apply = declared;
}
