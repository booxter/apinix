lib: api: title: navigation:
let
  inherit (api) name version options;
  prefix = "apinix.${name}";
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

  # Group by the evaluated option path. Keep list items (*) and dynamic
  # attribute names (<name>) visible in nested fields.
  optionTable =
    parent: entries:
    let
      row =
        path: option:
        let
          field = lib.removePrefix "${parent}." path;
          description = option.description or null;
          help =
            if lib.hasPrefix "Manage the ``" (if description == null then "" else description) then
              null
            else
              description;
          default =
            if path == "${prefix}.apiVersion" then
              if api.defaultVersion == null then "Required" else "`${toString api.defaultVersion}`"
            else if option ? default then
              "`${cell option.default.text}`"
            else
              "Required";
        in
        "| ${fieldLabel field help} | ${cell option.type} | ${default} |";
    in
    table "Option | Type | Default" (lib.mapAttrsToList row entries);

  basics = lib.filterAttrs (
    _: option:
    builtins.length option.loc >= 3
    && !(builtins.elem (builtins.elemAt option.loc 2) [
      "settings"
      "resources"
    ])
  ) options;

  resourceInfo =
    resource:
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
          assignment = key: value: "${key} = ${lib.strings.escapeNixString value};";
          example = values: "`{ ${lib.concatStringsSep " " (lib.mapAttrsToList assignment values)} }`";
        in
        "Examples for `${field}` include " + lib.concatMapStringsSep ", " example examples + ".";
      dependency = field: target: "`${field}` uses names from [`${target}`](#resources-${target}).";
    in
    lib.concatStringsSep "\n\n" (
      [
        (
          if resource.ordered or false then
            "Declare a list in display order. Apinix matches by ${identity} and keeps other entries after yours."
          else if builtins.isList resource.identity then
            "The key is a local label. Apinix matches entries by ${identity}."
          else
            "Use ${identity} as the key."
        )
        "Apinix can ${operations} entries."
      ]
      ++ references
      ++ lib.mapAttrsToList dependency (resource.requires or { })
      ++ lib.mapAttrsToList builtinsFor (resource.choices or { })
      ++ lib.mapAttrsToList examplesFor (resource.examples or { })
    );

  implementation = import ./implementation-doc.nix { inherit lib text; };

  # Fail the build if NixOS drops a section or one of its schema fields.
  itemPath =
    kind: definition:
    lib.optionalString (kind == "resources" && !(definition.keyed or false)) (
      if definition.ordered or false then ".*" else ".<name>"
    );
  expected =
    kind: definitions:
    lib.concatLists (
      lib.mapAttrsToList (
        key: definition:
        let
          parent = "${prefix}.${kind}.${key}";
          path = parent + itemPath kind definition;
        in
        [ parent ] ++ map (field: "${path}.${field}") (builtins.attrNames definition.settings.properties)
      ) definitions
    );
  missing = lib.filter (path: !(builtins.hasAttr path options)) (
    expected "settings" api.schema.sections ++ expected "resources" api.schema.resources
  );

  optionFields =
    parent: path: _:
    let
      fields = lib.filterAttrs (key: _: lib.hasPrefix "${parent}." key) options;
    in
    if fields == { } then "Use `{ }` to declare an entry." else optionTable path fields;

  group =
    fields: kind: key:
    let
      definition =
        if kind == "resources" then api.schema.resources.${key} else api.schema.sections.${key};
      parent = "${prefix}.${kind}.${key}";
      path = parent + itemPath kind definition;
    in
    ''
      ### `${key}` {#${kind}-${key}}

      `${path}`

      ${lib.optionalString (kind == "resources") (resourceInfo definition)}

      ${fields parent path definition}
      ${lib.optionalString (kind == "resources" && definition ? implementations) ''
        **Implementation fields**

        ${lib.optionalString (
          definition.variant ? group
        ) "Set these options under `${definition.variant.group}.<name>`."}

        ${lib.concatStringsSep "\n" (
          lib.mapAttrsToList (implementation definition.variant) definition.implementations
        )}
      ''}
    '';

  groups =
    kind:
    let
      parents = lib.filterAttrs (
        _: option: builtins.length option.loc == 4 && builtins.elemAt option.loc 2 == kind
      ) options;
    in
    lib.concatMapStringsSep "\n" (option: group optionFields kind (lib.last option.loc)) (
      builtins.attrValues parents
    );
in
assert lib.assertMsg (
  missing == [ ]
) "Missing ${name} options: ${lib.concatStringsSep ", " missing}";
''
  # ${title}

  ${navigation}

  ${if api.tested then "Covered by NixOS tests" else "Untested"}${
    lib.optionalString (version != null && version == api.defaultVersion) " · Default API"
  }

  ## Setup

  `${prefix}`

  ${optionTable prefix basics}

  A default of `null` leaves the current value alone. Replace `<name>` with
  your entry's key. A `*` stands for one item in a list.

  ## Settings

  ${groups "settings"}

  ${lib.optionalString (api.schema.resources != { }) ''
    ## Resources

    ${groups "resources"}
  ''}
''
