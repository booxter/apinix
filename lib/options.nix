{
  lib,
  variant ? { },
  implementations ? { },
}:
schema:
let
  fieldType =
    field:
    if field ? reference then
      lib.types.either lib.types.int lib.types.nonEmptyStr
    else if field ? enum then
      lib.types.enum field.enum
    else if field.type == "boolean" then
      lib.types.bool
    else if field.type == "integer" && field.format or null == "int32" then
      lib.types.ints.s32
    else if field.type == "integer" then
      lib.types.int
    else if field.type == "any" then
      lib.types.anything
    else if field.type == "object" && field ? properties then
      objectType field.properties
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
    else if field.type == "string" && field.pattern or null == "^/" then
      lib.types.strMatching "/.*"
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
  objectType =
    properties:
    lib.types.submodule (
      { config, ... }:
      let
        # Keep the selector's own type independent of its value. An existing
        # entry or plugin may have no template at evaluation time.
        hasSelector = variant ? discriminator && builtins.hasAttr variant.discriminator properties;
        selected = if hasSelector then config.${variant.discriminator} or null else null;
        template = if selected == null then null else implementations.${selected} or null;
        dependent = import ./implementation-options.nix { inherit lib; } template;
      in
      {
        options = lib.mapAttrs option (
          properties
          // lib.optionalAttrs hasSelector {
            ${variant.fields} = if template == null then properties.${variant.fields} else dependent.fields;
          }
          // lib.optionalAttrs (hasSelector && variant ? secrets) {
            ${variant.secrets} =
              if template == null then properties.${variant.secrets} else dependent.secretFiles;
          }
        );
      }
    );
in
lib.mkOption {
  type = objectType schema.properties;
  default = { };
  # Only null means unmanaged. Empty strings, zero and false are explicit.
  apply = declared;
}
