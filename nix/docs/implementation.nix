{ lib, text }:
syntax: layout:
let
  inherit (import ../../lib/credentials.nix { inherit lib; }) splitFields;
  names = options: builtins.attrNames (import ../../lib/choice-names.nix { inherit lib; } options);
  choices =
    labels:
    if labels == [ ] then
      "No unambiguous names"
    else
      lib.concatMapStringsSep ", " (name: "`${text name}`") labels;

  label =
    field:
    if field ? reference then
      "[`${field.reference}`](#resources-${field.reference}) name"
    else if field ? selectOptions then
      choices (names field.selectOptions)
    else if field ? dynamicChoices then
      "name or list of names from the source server"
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
      optionalFile = layout ? secrets && options.optionalFiles ? ${name};
      option = if options.fileOnly ? ${name} then file else "${layout.fields}.${key}";
      help = text (field.description or "");
      link = lib.optionalString (field ? helpLink) " [Help](<${field.helpLink}>)";
      paths = [ option ] ++ lib.optional optionalFile file;
    in
    {
      inherit paths;
      facts = {
        inherit (field) type;
      }
      // lib.optionalAttrs (field ? selectOptions) { choices = names field.selectOptions; }
      // builtins.intersectAttrs {
        reference = null;
        dynamicChoices = null;
        items = null;
      } field;
      markdown = "    | `${lib.concatStringsSep "`<br>or `" paths}` | ${label field} | ${help}${link} |";
    };
in
implementation: fields:
let
  options = splitFields fields;
  rows = lib.mapAttrsToList (row options) fields;
in
{
  inherit rows;
  markdown = ''
    ??? example "${implementation}"
        `${syntax.assignment layout.selector implementation}`

    ${lib.optionalString (fields != { }) ''
          | ${syntax.heading} | Type or choices | Description |
          | --- | --- | --- |
      ${lib.concatMapStringsSep "\n" (entry: entry.markdown) rows}
    ''}
  '';
}
