lib: api: navigation:
let
  inherit (api) name version options;
  prefix = "apinix.${name}";
  title = lib.strings.toSentenceCase name;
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

  # Group by the evaluated option path. Keep list items (*) and dynamic
  # attribute names (<name>) visible in nested fields.
  table =
    parent: entries:
    let
      row =
        path: option:
        let
          field = lib.removePrefix "${parent}." path;
          description = option.description or null;
          help = lib.optionalString (
            description != null && description != "" && !(lib.hasPrefix "Manage the ``" description)
          ) "<br>${text description}";
          default =
            if path == "${prefix}.apiVersion" then
              if api.defaultVersion == null then "Required" else "`${toString api.defaultVersion}`"
            else if option ? default then
              "`${cell option.default.text}`"
            else
              "Required";
        in
        "| `${field}`${help} | ${cell option.type} | ${default} |";
    in
    ''
      | Option | Type | Default |
      | --- | --- | --- |
      ${lib.concatStringsSep "\n" (lib.mapAttrsToList row entries)}
    '';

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

  group =
    kind: key:
    let
      parent = "${prefix}.${kind}.${key}";
      fields = lib.filterAttrs (path: _: lib.hasPrefix "${parent}." path) options;
      path = parent + itemPath kind api.schema.${kind}.${key};
    in
    ''
      ### `${key}` {#${kind}-${key}}

      `${path}`

      ${lib.optionalString (kind == "resources") (resourceInfo api.schema.resources.${key})}

      ${if fields == { } then "Use `{ }` to declare an entry." else table path fields}
      ${lib.optionalString (kind == "resources" && api.schema.resources.${key} ? implementations) ''
        **Implementation fields**

        ${lib.optionalString (api.schema.resources.${key}.variant ? group)
          "Set these options under `${api.schema.resources.${key}.variant.group}.<name>`."
        }

        ${lib.concatStringsSep "\n" (
          lib.mapAttrsToList (implementation
            api.schema.resources.${key}.variant
          ) api.schema.resources.${key}.implementations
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
    lib.concatMapStringsSep "\n" (option: group kind (lib.last option.loc)) (
      builtins.attrValues parents
    );
in
assert lib.assertMsg (
  missing == [ ]
) "Missing ${name} options: ${lib.concatStringsSep ", " missing}";
''
  # ${title}${lib.optionalString (version != null) " · API v${toString version}"}

  ${navigation}

  ${if api.tested then "Covered by NixOS tests" else "Untested"}${
    lib.optionalString (version != null && version == api.defaultVersion) " · Default API"
  }

  ## Setup

  `${prefix}`

  ${table prefix basics}

  A default of `null` leaves the current value alone. Replace `<name>` with
  your entry's key. A `*` stands for one item in a list.

  ## Settings

  ${groups "settings"}

  ${lib.optionalString (api.schema.resources != { }) ''
    ## Resources

    ${groups "resources"}
  ''}
''
