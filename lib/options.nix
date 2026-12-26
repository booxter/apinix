{
  lib,
  path ? [ "settings" ],
  layout ? { },
  fieldsByImplementation ? { },
}:
schema:
let
  inherit (import ./credentials.nix { inherit lib; }) splitFields;
  numericType =
    field:
    let
      base =
        if field.type == "number" then
          lib.types.number
        else if field.format or null == "int32" && !(field ? minimum && field ? maximum) then
          lib.types.ints.s32
        else
          lib.types.int;
      bound = value: lib.removeSuffix ".0" (builtins.toJSON value);
      minimum = lib.optionalString (field ? minimum) " >= ${bound field.minimum}";
      maximum = lib.optionalString (field ? maximum) " <= ${bound field.maximum}";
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
        names = import ./choice-names.nix { inherit lib; } field.selectOptions;
        ids = lib.types.enum (map (option: option.value) field.selectOptions);
        choice =
          if names == { } then
            ids
          else
            lib.types.coercedTo (lib.types.enum (builtins.attrNames names)) (name: names.${name}) ids;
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

  option =
    layout: name: field:
    let
      type =
        if layout.group or null == name then
          lib.types.attrsOf (
            objectType (removeAttrs layout [ "group" ]) field.additionalProperties.properties
          )
        else
          fieldType field;
    in
    lib.mkOption {
      type = lib.types.nullOr type;
      default = null;
      description = field.description or "Manage the ``${name}`` setting.";
    };
  objectType =
    layout: properties:
    lib.types.submodule (
      { config, ... }:
      let
        # Keep the selector's own type independent of its value. An existing
        # entry or plugin may have no known fields at evaluation time.
        hasSelector = layout ? selector && !(layout ? group);
        implementation = if hasSelector then config.${layout.selector} or null else null;
        selectedFields =
          if implementation == null then null else fieldsByImplementation.${implementation} or null;
        fieldOptions = splitFields selectedFields;
      in
      {
        options = lib.mapAttrs (option layout) (
          properties
          // lib.optionalAttrs hasSelector {
            ${layout.fields} =
              if selectedFields == null then properties.${layout.fields} else fieldOptions.inlineFields;
          }
          // lib.optionalAttrs (hasSelector && layout ? secrets) {
            ${layout.secrets} =
              if selectedFields == null then properties.${layout.secrets} else fieldOptions.fileFields;
          }
        );
      }
    );
in
lib.mkOption {
  type = objectType layout schema.properties;
  default = { };
  # Only null means unmanaged. Empty strings, zero and false are explicit.
  apply = import ./validate.nix { inherit lib; } path schema;
}
