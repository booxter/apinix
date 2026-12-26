{ lib, text }:
syntax: layout:
let
  inherit (import ../../lib/credentials.nix { inherit lib; }) splitFields;
  choices =
    options:
    let
      names = import ../../lib/choice-names.nix { inherit lib; } options;
      choice =
        item:
        "`${toString item.value}` "
        + (if names ? ${item.name} then "or `${text item.name}`" else "(${text item.name}, ID only)");
    in
    lib.concatMapStringsSep ", " choice options;

  label =
    field:
    if field ? reference then
      "[`${field.reference}`](#resources-${field.reference}) name or ID"
    else if field ? selectOptions then
      choices field.selectOptions
    else if field.type == "array" then
      if field.items.type == "any" then "list" else "list of ${label field.items}"
    else if field.type == "secret" then
      "absolute file path"
    else if field.type == "any" then
      "checked by the service"
    else
      field.type;

  row =
    options: name: field:
    let
      key = syntax.key name;
      file = "${layout.secrets}.${key}";
      alternative = lib.optionalString (
        layout ? secrets && options.optionalFiles ? ${name}
      ) "<br>or `${file}`";
      option = if options.fileOnly ? ${name} then file else "${layout.fields}.${key}";
      help = text (field.description or "");
      link = lib.optionalString (field ? helpLink) " [Help](<${field.helpLink}>)";
    in
    "    | `${option}`${alternative} | ${label field} | ${help}${link} |";
in
implementation: fields:
let
  options = splitFields fields;
in
''
  ??? example "${implementation}"
      `${syntax.assignment layout.selector implementation}`

  ${lib.optionalString (fields != { }) ''
        | ${syntax.heading} | Type or choices | Description |
        | --- | --- | --- |
    ${lib.concatStringsSep "\n" (lib.mapAttrsToList (row options) fields)}
  ''}
''
