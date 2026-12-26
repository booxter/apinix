{ lib }:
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
  checkEntry =
    references: entry:
    lib.mapAttrsToList (
      path: ref:
      let
        names = lib.attrByPath (lib.splitString "." path) [ ] entry;
      in
      map (check ref.resource) (lib.toList names)
    ) references;
  checkCollection =
    name: entries:
    let
      references = definitions.${name}.references or { };
    in
    if references == { } then
      entries
    else
      builtins.deepSeq (map (checkEntry references) (builtins.attrValues entries)) entries;
in
lib.mapAttrs checkCollection resources
