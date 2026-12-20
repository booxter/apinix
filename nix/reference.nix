lib: api:
let
  inherit (api) name version options;
  prefix = "apinix.${name}";
  title = lib.strings.toSentenceCase name;
  cell = text: lib.replaceStrings [ "|" "\n" ] [ "\\|" " " ] text;

  # Group by the evaluated option path. Keep list items (*) and dynamic
  # attribute names (<name>) visible in nested fields.
  table =
    parent: entries:
    let
      row =
        path: option:
        let
          field = lib.removePrefix "${parent}." path;
          default = if option ? default then "`${cell option.default.text}`" else "Required";
        in
        "| `${field}` | ${cell option.type} | ${default} |";
    in
    ''
      | Option | Type | Default |
      | --- | --- | --- |
      ${lib.concatStringsSep "\n" (lib.mapAttrsToList row entries)}
    '';

  basics = lib.filterAttrs (
    _: option:
    builtins.length option.loc == 3
    && !(builtins.elem (lib.last option.loc) [
      "settings"
      "resources"
    ])
  ) options;

  group =
    kind: key:
    let
      parent = "${prefix}.${kind}.${key}";
      fields = lib.filterAttrs (path: _: lib.hasPrefix "${parent}." path) options;
      path = parent + lib.optionalString (kind == "resources") ".<name>";
    in
    ''
      ### `${key}` {#${kind}-${key}}

      `${path}`

      ${if fields == { } then "Use `{ }` to declare an entry." else table path fields}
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
''
  # ${title} · API v${toString version}

  Package `${api.schema.version}` · ${
    if api.tested then "Covered by NixOS tests" else "Untested"
  }${lib.optionalString api.isDefault " · Default API"}

  ## Setup

  `${prefix}`

  ${table prefix basics}

  A default of `null` leaves the current value alone. Replace `<name>` with
  your entry's key. A `*` stands for one item in a list.

  ## Settings

  ${groups "settings"}

  ## Resources

  ${groups "resources"}
''
