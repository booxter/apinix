lib: variant:
let
  # Upstream descriptions are plain text, including literal brackets and pipes.
  text =
    value:
    lib.replaceStrings
      [
        "|"
        "\n"
        "["
        "]"
        "`"
        "{"
        "}"
      ]
      [
        "&#124;"
        " "
        "&#91;"
        "&#93;"
        "&#96;"
        "&#123;"
        "&#125;"
      ]
      (lib.escapeXML value);

  choices =
    item:
    lib.concatStringsSep ", " (
      lib.zipListsWith (value: label: "`${toString value}` ${text label}") item.enum item.enumNames
    );

  label =
    field:
    if field ? reference then
      "[`${field.reference}`](#resources-${field.reference}) name or ID"
    else if field ? enum then
      choices field
    else if field.type == "array" then
      if field.items.type == "any" then "list" else "list of ${label field.items}"
    else if field.type == "secret" then
      "absolute file path"
    else if field.type == "any" then
      "checked by the service"
    else
      field.type;

  row =
    name: field:
    let
      key = lib.strings.escapeNixIdentifier name;
      option = if field.type == "secret" then "${variant.secrets}.${key}" else "${variant.fields}.${key}";
      help = text (field.description or "");
      link = lib.optionalString (field ? helpLink) " [Help](<${field.helpLink}>)";
    in
    "    | `${option}` | ${label field} | ${help}${link} |";
in
implementation: fields: ''
  ??? example "${implementation}"
      `${variant.discriminator} = ${lib.strings.escapeNixString implementation};`

  ${lib.optionalString (fields != { }) ''
        | Option | Type or choices | Description |
        | --- | --- | --- |
    ${lib.concatStringsSep "\n" (lib.mapAttrsToList row fields)}
  ''}
''
