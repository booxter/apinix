lib:
let
  cell = text: lib.replaceStrings [ "|" "\n" ] [ "\\|" " " ] text;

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

  table = header: rows: ''
    | ${header} |
    | --- | --- | --- |
    ${lib.concatStringsSep "\n" rows}
  '';

  fieldLabel =
    name: description:
    "`${name}`"
    + lib.optionalString (description != null && description != "") "<br>${text description}";

  resourceInfo =
    syntax: resource:
    let
      keys = lib.toList resource.identity;
      identity = lib.concatMapStringsSep " and " (key: "`${key}`") keys;
      operations = lib.concatStringsSep " and " (
        lib.optional resource.create "create" ++ lib.optional resource.update "update"
      );
      reference =
        alias: ref:
        "`${alias}` selects ${
          if ref.many then "entries" else "an entry"
        } from [`${ref.resource}`](#resources-${ref.resource}) by name.";
      references = lib.mapAttrsToList reference (resource.references or { });
      builtinsFor =
        field: names:
        "Built-in choices for `${field}` include "
        + lib.concatMapStringsSep ", " (name: "`${name}`") names
        + ".";
      examplesFor =
        field: examples:
        let
          example = values: "`${syntax.example values}`";
        in
        "Examples for `${field}` include " + lib.concatMapStringsSep ", " example examples + ".";
      dependency = field: target: "`${field}` refers to [`${target}`](#resources-${target}).";
    in
    lib.concatStringsSep "\n\n" (
      [
        (
          if resource.ordered or false then
            "Declare a list in display order. Apinix matches by ${identity} and keeps other entries after yours."
          else if resource.fixedKeys or false then
            "Use the named entries listed below."
          else if builtins.isList resource.identity then
            "The key is a local label. Apinix matches entries by ${identity}."
          else
            "Use ${identity} as the key."
        )
        "Apinix can ${operations} entries."
      ]
      ++ references
      ++ lib.mapAttrsToList dependency (resource.requires or { })
      ++ lib.mapAttrsToList (
        field: target:
        "For `${field}`, use the key of an enabled entry declared in [`${target}`](#resources-${target})."
      ) (resource.requiresEnabled or { })
      ++ lib.mapAttrsToList builtinsFor (resource.choices or { })
      ++ lib.mapAttrsToList examplesFor (resource.examples or { })
    );

  implementation = import ./implementation.nix { inherit lib text; };

  indexRows =
    prefix: rows:
    let
      entries = lib.concatMap (
        row: map (path: lib.nameValuePair "${prefix}.${path}" row.facts) row.paths
      ) rows;
      indexed = builtins.listToAttrs entries;
    in
    assert lib.assertMsg (
      builtins.length entries == builtins.length (builtins.attrNames indexed)
    ) "Duplicate field in ${prefix}";
    indexed;

  itemPath =
    kind: definition:
    lib.optionalString (kind == "resources" && !(definition.fixedKeys or false)) (
      if definition.ordered or false then ".*" else ".<name>"
    );

  groups =
    {
      prefix,
      fields,
      syntax,
    }:
    kind: definitions:
    let
      group =
        key: definition:
        let
          parent = "${prefix}${kind}.${key}";
          path = parent + itemPath kind definition;
          name = "${kind}.${key}";
          entries = fields parent path definition;
          implementations = lib.mapAttrs (implementation syntax definition.fieldLayout) (
            definition.fieldsByImplementation or { }
          );
          indexImplementation =
            selector: entry:
            let
              groupName = "${name} [${selector}]";
            in
            { "${groupName}" = { }; } // indexRows groupName entry.rows;
        in
        {
          inventory = {
            "${name}" = { };
          }
          // indexRows name entries.rows
          // lib.concatMapAttrs indexImplementation implementations;
          markdown = ''
            ### `${key}` {#${kind}-${key}}

            `${path}`${
              if kind == "resources" then
                " or `${prefix}resourceFiles.${key}`"
              else
                " and `${prefix}settingsFiles.${key}`"
            }

            ${lib.optionalString (kind == "resources") (resourceInfo syntax definition)}

            ${entries.markdown}
            ${lib.optionalString (kind == "resources" && definition ? fieldsByImplementation) ''
              **${
                if definition.fieldLayout ? group then
                  "Settings for each condition type"
                else
                  "Settings for each `${key}` type"
              }**

              Expand a type to see its `${definition.fieldLayout.selector}` value and the fields it accepts.

              ${lib.optionalString (definition.fieldLayout ? secrets) ''
                Use an absolute file path under `${definition.fieldLayout.secrets}`. When two paths
                are shown, choose one. A quoted key includes the dots inside its quotes.
              ''}

              ${lib.optionalString (
                definition.fieldLayout ? group
              ) "Set these options under `${definition.fieldLayout.group}.<name>`."}

              ${lib.concatStringsSep "\n" (lib.mapAttrsToList (_: entry: entry.markdown) implementations)}
            ''}
          '';
        };
      sections = lib.mapAttrsToList group definitions;
    in
    {
      inventory = lib.mergeAttrsList (map (section: section.inventory) sections);
      markdown = lib.concatMapStringsSep "\n" (section: section.markdown) sections;
    };
in
{
  inherit
    cell
    text
    table
    fieldLabel
    itemPath
    indexRows
    groups
    ;
}
