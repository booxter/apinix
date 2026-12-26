{ lib }:
let
  # Check the merged declaration. An individual module may supply only
  # part of a record, and submodule defaults can occur inside lists.
  declared =
    value:
    if builtins.isList value then
      map declared value
    else if builtins.isAttrs value then
      lib.mapAttrs (_: declared) (lib.filterAttrs (_: item: item != null) value)
    else
      value;

  firstError = lib.findFirst (error: error != null) null;

  # The artifact check restricts property names to full-match patterns
  # shared by the Nix and runtime regular expression engines.
  validName =
    rule: key:
    (!(rule ? pattern) || builtins.match rule.pattern key != null)
    && !(builtins.elem key (rule.not.enum or [ ]));

  checkObject =
    path: schema: value:
    let
      missing = builtins.filter (key: !(value ? ${key})) (schema.required or [ ]);
      child =
        key: item:
        let
          location = path ++ [ key ];
          field = schema.properties.${key} or (schema.additionalProperties or { });
        in
        if schema ? propertyNames && !(validName schema.propertyNames key) then
          "${lib.showOption location}: invalid property name"
        else
          check location field item;
    in
    if missing != [ ] then
      "${lib.showOption path}: missing ${lib.concatStringsSep ", " missing}"
    else
      firstError (lib.mapAttrsToList child value);

  checkList =
    path: schema: value:
    if builtins.length value < schema.minItems or 0 then
      "${lib.showOption path}: expected at least ${toString schema.minItems} items"
    else if schema.uniqueItems or false && lib.unique value != value then
      "${lib.showOption path}: duplicate items"
    else if schema ? items then
      firstError (lib.imap0 (i: check (path ++ [ (toString i) ]) schema.items) value)
    else
      null;

  check =
    path: schema: value:
    let
      matches = rule: check path rule value == null;
      condition =
        if !(schema ? "if") then
          null
        else if matches schema."if" then
          check path schema."then" value
        else
          check path (schema."else" or { }) value;
      choices = map (branch: lib.concatStringsSep ", " branch.required) schema.oneOf;
    in
    if !builtins.isAttrs schema || schema == { } then
      null
    else if schema ? const && value != schema.const then
      "${lib.showOption path}: expected constant"
    else if schema ? not && matches schema.not then
      "${lib.showOption path}: cannot set ${lib.concatStringsSep ", " schema.not.required} here"
    else if schema ? oneOf && lib.count matches schema.oneOf != 1 then
      "${lib.showOption path}: choose exactly one of ${lib.concatStringsSep " or " choices}"
    else if builtins.isAttrs value then
      firstError [
        (checkObject path schema value)
        condition
      ]
    else if builtins.isList value then
      checkList path schema value
    else
      null;
in
path: schema: raw:
let
  value = declared raw;
  error = check path schema value;
in
if error == null then value else throw error
