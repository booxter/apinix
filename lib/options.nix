{
  lib,
  variant ? { },
  implementations ? { },
}:
schema:
let
  numericType =
    field:
    let
      base =
        if field.type == "number" then
          lib.types.number
        else if field.format or null == "int32" then
          lib.types.ints.s32
        else
          lib.types.int;
      minimum = lib.optionalString (field ? minimum) " >= ${toString field.minimum}";
      maximum = lib.optionalString (field ? maximum) " <= ${toString field.maximum}";
    in
    if !(field ? minimum || field ? maximum) then
      base
    else
      (lib.types.addCheck base (
        value:
        (!(field ? minimum) || value >= field.minimum) && (!(field ? maximum) || value <= field.maximum)
      ))
      // {
        description = base.description + minimum + maximum;
      };

  fieldType =
    field:
    if field ? reference then
      lib.types.either lib.types.int lib.types.nonEmptyStr
    else if field ? selectOptions then
      let
        choice = lib.types.enum (map (option: option.value) field.selectOptions);
      in
      lib.types.either choice (lib.types.listOf choice)
    else if field ? enum then
      lib.types.enum field.enum
    else if !(field ? type) then
      lib.types.anything
    else if field.type == "boolean" then
      lib.types.bool
    else if field.type == "integer" || field.type == "number" then
      numericType field
    else if field.type == "any" then
      lib.types.anything
    else if field.type == "object" && field ? properties then
      objectType { } field.properties
    else if
      field.type == "object"
      && (field.additionalProperties or true == true || field.additionalProperties == { })
    then
      lib.types.attrsOf lib.types.anything
    else if field.type == "object" then
      lib.types.attrsOf (fieldType field.additionalProperties)
    else if field.type == "array" then
      lib.types.listOf (fieldType field.items)
    else if field.type == "string" && field.pattern or null == "^/" then
      lib.types.strMatching "/.*"
    else if field.type == "string" && field.minLength or 0 == 1 then
      lib.types.nonEmptyStr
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
    scope: name: field:
    let
      type =
        if scope.group or null == name then
          lib.types.attrsOf (objectType (removeAttrs scope [ "group" ]) field.additionalProperties.properties)
        else
          fieldType field;
    in
    lib.mkOption {
      type = lib.types.nullOr type;
      default = null;
      description = field.description or "Manage the ``${name}`` setting.";
    };
  objectType =
    scope: properties:
    lib.types.submodule (
      { config, ... }:
      let
        # Keep the selector's own type independent of its value. An existing
        # entry or plugin may have no template at evaluation time.
        hasSelector = scope ? discriminator && !(scope ? group);
        selected = if hasSelector then config.${scope.discriminator} or null else null;
        template = if selected == null then null else implementations.${selected} or null;
        dependent = import ./implementation-options.nix { inherit lib; } template;
      in
      {
        options = lib.mapAttrs (option scope) (
          properties
          // lib.optionalAttrs hasSelector {
            ${scope.fields} = if template == null then properties.${scope.fields} else dependent.fields;
          }
          // lib.optionalAttrs (hasSelector && scope ? secrets) {
            ${scope.secrets} = if template == null then properties.${scope.secrets} else dependent.secretFiles;
          }
        );
      }
    );
in
lib.mkOption {
  type = objectType variant schema.properties;
  default = { };
  # Only null means unmanaged. Empty strings, zero and false are explicit.
  apply = declared;
}
