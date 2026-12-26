{
  lib,
  prefix ? [ ],
}:
resource: resourceSchema:
let
  identity = lib.concatStringsSep " and " (lib.toList resourceSchema.identity);
  layout = resourceSchema.fieldLayout or { };
  fieldsByImplementation = resourceSchema.fieldsByImplementation or { };
  inherit (import ./credentials.nix { inherit lib; }) splitFields;
  # A partial update may omit its implementation. Protect every field
  # that could be a secret until a specific implementation is selected.
  secretFields = lib.concatMapAttrs (_: fields: (splitFields fields).fileOnly) fieldsByImplementation;
  path = prefix ++ [ resource ];
  validate = import ./validate.nix { inherit lib; };
  # Composite identities use the declared fields, not the local entry key.
  aliases = lib.mapAttrs' (name: ref: lib.nameValuePair ref.field name) (
    lib.filterAttrs (name: _: !(lib.hasInfix "." name)) (resourceSchema.references or { })
  );
  identityValue =
    entry: field:
    let
      alias = aliases.${field} or null;
      byName = alias != null && entry ? ${alias};
      source = if byName then alias else field;
      value = entry.${source} or null;
      normalized =
        if builtins.isList value && builtins.elem field (resourceSchema.unorderedIdentity or [ ]) then
          # Compare mixed names and IDs without equating "16" with 16.
          builtins.sort builtins.lessThan (map builtins.toJSON value)
        else
          value;
    in
    if value == null && !(builtins.elem field (resourceSchema.optionalIdentity or [ ])) then
      throw "${resource}: missing identity field ${field}${
        lib.optionalString (alias != null) " or ${alias}"
      }"
    else if byName && value != [ ] then
      { name = normalized; }
    else
      normalized;
  checkCollection =
    entries:
    let
      rows = if builtins.isList entries then entries else builtins.attrValues entries;
      identities = map (entry: map (identityValue entry) resourceSchema.identity) rows;
      field = resourceSchema.rankField;
      ranks = builtins.sort builtins.lessThan (
        map (row: row.${field}) (builtins.filter (row: row ? ${field}) rows)
      );
    in
    if resourceSchema ? rankField && ranks != lib.range 1 (builtins.length ranks) then
      throw "${resource}.${field}: ranks must start at 1 without gaps or duplicates"
    else if
      builtins.isList resourceSchema.identity
      && builtins.deepSeq identities (lib.unique identities != identities)
    then
      throw "${resource}: duplicate identity (${identity})"
    else
      entries;
  checkReference =
    values: name: ref:
    let
      parts = lib.splitString "." name;
      parent = lib.attrByPath (lib.init parts) { } values;
    in
    if parent ? ${lib.last parts} && parent ? ${ref.field} then
      throw "${resource}: choose ${name} or ${ref.field}"
    else
      true;
  removalFields = [
    "absent"
  ]
  ++ lib.optionals (builtins.isList resourceSchema.identity) resourceSchema.identity;
  checkEntry =
    key: fields:
    let
      values = validate (path ++ [ key ]) resourceSchema.settings fields;
      implementation = values.${layout.selector} or null;
      inlineFields = values.${layout.fields} or { };
      inlineSecrets =
        if
          layout ? secrets && (implementation == null || !(fieldsByImplementation ? ${implementation}))
        then
          builtins.attrNames (builtins.intersectAttrs secretFields inlineFields)
        else
          [ ];
      conflictingFields =
        if layout ? secrets then
          builtins.intersectAttrs inlineFields (values.${layout.secrets} or { })
        else
          { };
    in
    if
      lib.hasInfix "\n" key || lib.hasInfix "\r" key || builtins.match resourceSchema.pattern key == null
    then
      throw "Invalid ${resource} ${identity} '${key}', expected ${resourceSchema.pattern}"
    else if
      resourceSchema ? remove && values.absent or false && removeAttrs values removalFields != { }
    then
      throw "${resource}.${key}: removal takes only identity fields"
    else if inlineSecrets != [ ] then
      throw "${resource}.${key}: use ${layout.secrets} for ${lib.concatStringsSep ", " inlineSecrets}"
    else if conflictingFields != { } then
      throw "${resource}.${key}: choose ${layout.fields} or ${layout.secrets} for ${lib.concatStringsSep ", " (builtins.attrNames conflictingFields)}"
    else
      builtins.deepSeq (lib.mapAttrsToList (checkReference values) (
        resourceSchema.references or { }
      )) values;

  entryOption = import ./options.nix {
    inherit
      lib
      path
      layout
      fieldsByImplementation
      ;
  } resourceSchema.settings;
in
if resourceSchema.fixedKeys or false then
  entryOption
else if resourceSchema.ordered or false then
  lib.mkOption {
    type = lib.types.listOf entryOption.type;
    default = [ ];
    description = "Manage ${resource} in order, matching by ${identity}.";
    apply =
      entries:
      checkCollection (
        lib.imap0 (i: validate (path ++ [ (toString i) ]) resourceSchema.settings) entries
      );
  }
else
  lib.mkOption {
    type = lib.types.attrsOf entryOption.type;
    default = { };
    description = "Manage ${resource} entries by ${identity}.";
    apply = entries: checkCollection (lib.mapAttrs checkEntry entries);
  }
