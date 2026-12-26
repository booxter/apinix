lib: schema:
let
  inherit (import ./reference.nix lib)
    cell
    text
    fieldLabel
    table
    groups
    ;
  code = value: "`${cell (builtins.toJSON value)}`";
  choices = lib.concatMapStringsSep ", " code;
  typeLabel =
    field:
    if field ? reference then
      "${field.reference} name or ID"
    else if field.dynamicChoices.many or false then
      "list of names and IDs or string"
    else if field ? dynamicChoices && field.type == "array" then
      "name or ID, or list of both"
    else if field ? namedFlags then
      "list of names or ${field.type}"
    else if field.items.allowOtherIds or false then
      "list of names and IDs"
    else if field.allowOtherIds or false then
      "name or ID"
    else if field ? namedIds then
      "name"
    else if field.type or null == "array" then
      let
        item = typeLabel (field.items or { });
      in
      if item == "unspecified" then "list" else "list of ${item}s"
    else if builtins.isAttrs (field.additionalProperties or null) then
      "map"
    else
      field.type or "unspecified";

  constraints =
    field:
    if field ? namedFlags then
      [ "Distinct flags ${choices (builtins.attrNames field.namedFlags)}. An empty list sets zero." ]
    else if field ? namedIds then
      [ "Names ${choices (builtins.attrNames field.namedIds)}" ]
    else
      fieldConstraints field;

  fieldConstraints =
    field:
    lib.optional (field ? enum) "One of ${choices field.enum}"
    ++ lib.optional (field ? const) "Must equal ${code field.const}"
    ++ lib.optional (field ? minimum) "Minimum ${code field.minimum}"
    ++ lib.optional (field ? maximum) "Maximum ${code field.maximum}"
    ++ lib.optional (field ? minLength) "Minimum length ${toString field.minLength}"
    ++ lib.optional (field ? minItems) (
      if field.minItems == 1 then "At least one item" else "At least ${toString field.minItems} items"
    )
    ++ lib.optional (field.uniqueItems or false) "Unique items"
    ++ lib.optional (field ? pattern) "Pattern `${cell field.pattern}`"
    ++ lib.optional (field ? format) "Format `${cell field.format}`"
    ++ lib.optional (field ? propertyNames.pattern) "Key pattern `${cell field.propertyNames.pattern}`"
    ++ lib.optional (
      field ? propertyNames.not.enum
    ) "Excluded keys ${choices field.propertyNames.not.enum}"
    ++ lib.optional (field ? "if") (condition field)
    ++ lib.optional (field.createOnly or false) "Used only on creation"
    ++ lib.optional (field.immutable or false) "Cannot be changed"
    ++ lib.optional (field.deprecated or false) "Deprecated";

  # Render branch constraints where the user chooses the enclosing object.
  condition =
    field:
    let
      describe =
        rule:
        lib.concatStringsSep "<br>" (
          lib.mapAttrsToList (
            key: spec:
            if spec ? const then
              "`${key}` is ${code spec.const}"
            else
              "`${key}` · ${lib.concatStringsSep ", " (constraints spec)}"
          ) (rule.properties or { })
          ++ map (name: "`${name}`") (rule.required or [ ])
          ++ map (name: "omit `${name}`") (rule.not.required or [ ])
          ++ lib.optional (rule ? oneOf) (
            "Supply exactly one of " + lib.concatMapStringsSep " or " describe rule.oneOf
          )
        );
    in
    "When ${describe field."if"}<br>${describe (field."then" or { })}"
    + lib.optionalString (field ? "else") "<br>Otherwise ${describe field."else"}";

  # Object members are indexed under their own paths. Keep conditional
  # constraints on the enclosing object where they apply.
  rules =
    spec:
    lib.filterAttrs (
      key: _:
      builtins.elem key [
        "enum"
        "const"
        "minimum"
        "maximum"
        "minLength"
        "minItems"
        "uniqueItems"
        "pattern"
        "format"
        "propertyNames"
        "if"
        "then"
        "else"
        "createOnly"
        "immutable"
        "deprecated"
        "reference"
        "dynamicChoices"
        "allowOtherIds"
      ]
    ) spec
    // lib.optionalAttrs (spec ? namedFlags) { flags = builtins.attrNames spec.namedFlags; }
    // lib.optionalAttrs (spec ? namedIds) { choices = builtins.attrNames spec.namedIds; };

  requirement =
    facts:
    if facts.required or false then
      [ "Required" ]
    else if facts.onCreate.required or false then
      let
        names = facts.onCreate.alternatives or [ ];
        other = lib.optionalString (names != [ ]) (
          " or supply " + lib.concatMapStringsSep " or " (key: "`${key}`") names
        );
      in
      [ "Required on creation${other}" ]
    else
      [ ];

  # Keep creation rules separate as we descend through optional objects.
  rows =
    prefix: field: creation: references:
    let
      child =
        name: spec: onCreate:
        let
          path = prefix + name;
          # A required ID may also come from a name resolved before creation.
          alternatives = builtins.attrNames (lib.filterAttrs (_: ref: ref.field == name) references);
          create =
            rules onCreate
            // lib.optionalAttrs (builtins.elem name (creation.required or [ ])) (
              { required = true; } // lib.optionalAttrs (alternatives != [ ]) { inherit alternatives; }
            );
          facts = {
            type = typeLabel spec;
          }
          // rules spec
          // lib.optionalAttrs (builtins.elem name (field.required or [ ])) { required = true; }
          // lib.optionalAttrs (create != { }) { onCreate = create; };
          notes =
            requirement facts ++ constraints spec ++ map (rule: "On creation · ${rule}") (constraints onCreate);
          label = fieldLabel path (spec.description or null);
        in
        [
          {
            inherit facts;
            paths = [ path ];
            markdown = "| ${label} | ${facts.type} | ${lib.concatStringsSep "<br>" notes} |";
          }
        ]
        ++ lib.optionals (!(spec ? namedIds)) (rows "${path}." spec onCreate { });
    in
    lib.concatLists (
      lib.mapAttrsToList (name: spec: child name spec (creation.properties.${name} or { })) (
        field.properties or { }
      )
    )
    ++ lib.optionals (field ? items) (
      if constraints field.items != [ ] || field.items ? description then
        child "*" field.items (creation.items or { })
      else
        rows "${prefix}*." field.items (creation.items or { }) { }
    )
    ++ lib.optionals (builtins.isAttrs (field.additionalProperties or null)) (
      child "<name>" field.additionalProperties (creation.additionalProperties or { })
    );

  fields =
    _: _: definition:
    let
      model = definition.settings;
      entries = rows "" model (model.onCreate or { }) (definition.references or { });
      pattern = definition.pattern or ".+";
    in
    {
      rows = entries;
      markdown =
        lib.optionalString (
          pattern != ".+" && !(definition.ordered or false)
        ) "Key pattern `${cell pattern}`\n\n"
        + lib.optionalString (model ? description) "${text model.description}\n\n"
        + (
          if entries == [ ] then
            "Use `{}` to declare an entry."
          else
            table "Field | Type | Constraints" (map (entry: entry.markdown) entries)
        );
    };

  render = groups {
    prefix = "";
    inherit fields;
    syntax = rec {
      heading = "Field";
      key = name: if lib.hasInfix "." name then builtins.toJSON name else name;
      assignment = name: value: "${key name}: ${builtins.toJSON value}";
      example = values: "{${lib.concatStringsSep ", " (lib.mapAttrsToList assignment values)}}";
    };
  };
  settings = render "settings" schema.sections;
  resources = render "resources" schema.resources;
in
{
  inventory = settings.inventory // resources.inventory;
  markdown = ''
    Omit fields you want to leave unchanged. Replace `<name>` with an entry's key.
    A `*` stands for one list item. Required fields apply within their containing object.

    ${lib.optionalString (schema.sections != { }) ''
      ## Settings

      For a private field, use its `settingsFiles` path with an absolute filename
      or `{path: /run/secrets/value, format: json}`. A path selects text for strings
      and YAML otherwise. Keep credential options under `settings`.

      ${settings.markdown}
    ''}
    ${lib.optionalString (schema.resources != { }) ''
      ## Resources

      For a private collection, use its `resourceFiles` path with an absolute
      filename or `{path: /run/secrets/entries, format: json}`. The default is YAML.

      ${resources.markdown}
    ''}
  '';
}
