lib: api:
let
  inherit (api) name version options;
  prefix = "services.${name}.apinix";
  inherit (import ./reference.nix lib)
    cell
    table
    fieldLabel
    itemPath
    indexRows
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
              if api.defaultVersion == null then null else toString api.defaultVersion
            else if option ? default then
              option.default.text
            else
              null;
          value = if default == null then "Required" else "`${cell default}`";
        in
        {
          paths = [ field ];
          facts = {
            inherit (option) type;
            inherit default;
          };
          markdown = "| ${fieldLabel field help} | ${cell option.type} | ${value} |";
        };
      rows = lib.mapAttrsToList row entries;
    in
    {
      inherit rows;
      markdown =
        if rows == [ ] then
          "Use `{ }` to declare an entry."
        else
          table "Option | Type | Default" (map (entry: entry.markdown) rows);
    };

  basics = lib.filterAttrs (
    _: option:
    builtins.length option.loc >= 4
    && !(builtins.elem (builtins.elemAt option.loc 3) [
      "settings"
      "settingsFiles"
      "resources"
      "resourceFiles"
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
    parent: path: definition:
    let
      # Present a named choice as one option, hiding its underlying object.
      named = lib.mapAttrs' (key: field: lib.nameValuePair "${path}.${key}" field.namedIds) (
        lib.filterAttrs (_: field: field ? namedIds) definition.settings.properties
      );
      visible =
        key: _:
        lib.hasPrefix "${parent}." key
        && !(lib.any (name: lib.hasPrefix "${name}." key) (builtins.attrNames named));
      fields = lib.mapAttrs (
        key: option:
        option
        // lib.optionalAttrs (named ? ${key}) {
          type =
            "null or one of " + lib.concatMapStringsSep ", " builtins.toJSON (builtins.attrNames named.${key});
        }
      ) (lib.filterAttrs visible options);
    in
    optionTable path fields;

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
  setup = optionTable prefix basics;
  settings = render "settings" api.schema.sections;
  resources = render "resources" api.schema.resources;
in
assert lib.assertMsg (
  missing == [ ]
) "Missing ${name} options: ${lib.concatStringsSep ", " missing}";
{
  inventory = indexRows "setup" setup.rows // settings.inventory // resources.inventory;
  markdown = title: navigation: ''
    # ${title}

    ${navigation}

    ${if api.tested then "Covered by NixOS tests" else "Untested"}${
      lib.optionalString (version != null && version == api.defaultVersion) " · Default API"
    }

    ## Setup

    `${prefix}`

    ${setup.markdown}

    A default of `null` leaves the current value alone. Replace `<name>` with
    your entry's key. A `*` stands for one item in a list.

    ## Settings

    Use `settingsFiles` for individual section fields loaded at runtime.
    A path selects text for strings and YAML otherwise. Credential options
    such as `passwordFile` stay under `settings`.

    ${settings.markdown}

    ${lib.optionalString (api.schema.resources != { }) ''
      ## Resources

      For a private collection, set its `resourceFiles` option to an absolute
      path or to `{ path = "/run/secrets/entries"; format = "json"; }`.
      The default format is YAML.

      ${resources.markdown}
    ''}
  '';
}
