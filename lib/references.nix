{
  lib,
  files ? { },
  sections,
  settings,
}:
definitions: resources:
let
  # Undeclared names may exist on the server. Only explicit removals
  # contradict a reference before we can look it up.
  check =
    target: key:
    if definitions.${target} ? remove && resources.${target}.${key}.absent or false then
      throw "Reference to removed ${target}.${key}"
    else
      true;
  checkSection =
    name: values:
    lib.mapAttrsToList (
      key: value:
      let
        field = sections.${name}.settings.properties.${key};
      in
      if field ? reference && builtins.isString value then check field.reference value else true
    ) values;
  checkEnabled =
    entry: field: target:
    let
      key = entry.${field};
    in
    if !(entry ? ${field}) || files ? ${target} then
      true
    else if resources ? ${target}.${key} && resources.${target}.${key}.enabled or true then
      true
    else
      throw "${field} requires a declared, enabled entry in ${target}";
  checkEntry =
    references: enabled: entry:
    lib.mapAttrsToList (
      path: ref:
      let
        names = lib.attrByPath (lib.splitString "." path) [ ] entry;
      in
      map (check ref.resource) (lib.toList names)
    ) references
    ++ lib.mapAttrsToList (checkEnabled entry) enabled;
  checkCollection =
    name: entries:
    let
      references = definitions.${name}.references or { };
      enabled = definitions.${name}.requiresEnabled or { };
    in
    if references == { } && enabled == { } then
      entries
    else
      builtins.deepSeq (map (checkEntry references enabled) (builtins.attrValues entries)) entries;
in
builtins.deepSeq (lib.mapAttrsToList checkSection settings) (lib.mapAttrs checkCollection resources)
