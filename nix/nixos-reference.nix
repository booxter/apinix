lib: api: title: navigation:
let
  inherit (api) name version options;
  prefix = "services.${name}.apinix";
  inherit (import ./reference.nix lib)
    cell
    table
    fieldLabel
    itemPath
    groups
    ;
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
            if description != null && lib.hasPrefix "Manage the ``" description then null else description;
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
    builtins.length option.loc >= 4
    && !(builtins.elem (builtins.elemAt option.loc 3) [
      "settings"
      "resources"
    ])
  ) options;

  # Fail the build if NixOS drops a section or one of its schema fields.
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

  render = groups {
    prefix = "${prefix}.";
    fields = optionFields;
    syntax = rec {
      heading = "Option";
      key = lib.strings.escapeNixIdentifier;
      assignment = name: value: "${key name} = ${lib.strings.escapeNixString value};";
      example = values: "{ ${lib.concatStringsSep " " (lib.mapAttrsToList assignment values)} }";
    };
  };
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

  ${render "settings" api.schema.sections}

  ${lib.optionalString (api.schema.resources != { }) ''
    ## Resources

    ${render "resources" api.schema.resources}
  ''}
''
