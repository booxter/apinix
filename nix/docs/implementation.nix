{ lib, text }:
syntax: variant:
let
  optionsFor = import ../../lib/implementation-options.nix { inherit lib; };
  choices =
    options: lib.concatMapStringsSep ", " (item: "`${toString item.value}` ${text item.name}") options;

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
      file = "${variant.secrets}.${key}";
      alternative = lib.optionalString (
        variant ? secrets && options.optionalFiles ? ${name}
      ) "<br>or `${file}`";
      option = if options.fileOnly ? ${name} then file else "${variant.fields}.${key}";
      help = text (field.description or "");
      link = lib.optionalString (field ? helpLink) " [Help](<${field.helpLink}>)";
    in
    "    | `${option}`${alternative} | ${label field} | ${help}${link} |";
in
implementation: fields:
let
  options = optionsFor fields;
in
''
  ??? example "${implementation}"
      `${syntax.assignment variant.discriminator implementation}`

  ${lib.optionalString (fields != { }) ''
        | ${syntax.heading} | Type or choices | Description |
        | --- | --- | --- |
    ${lib.concatStringsSep "\n" (lib.mapAttrsToList (row options) fields)}
  ''}
''
