{ lib }:
schema:
{ settings, resources, ... }:
let
  collect = f: values: lib.concatLists (lib.mapAttrsToList f values);

  # Follow declared values only, including credentials inside lists of objects.
  paths =
    model: value:
    if model ? secretFor then
      [ value ]
    else if model ? items then
      lib.concatMap (paths model.items) value
    else if model ? properties then
      collect (name: item: paths (model.properties.${name} or { }) item) value
    else
      [ ];

  collectionPaths =
    name: entries:
    let
      model = schema.resources.${name};
      variant = model.variant or { };
      entryPaths =
        entry:
        paths model.settings entry
        ++ lib.optionals (variant ? secrets) (builtins.attrValues (entry.${variant.secrets} or { }));
    in
    if model.keyed or false then
      paths model.settings entries
    else
      lib.concatMap entryPaths (if builtins.isList entries then entries else builtins.attrValues entries);

  sectionPaths = name: paths schema.sections.${name}.settings;
in
lib.unique (collect sectionPaths settings ++ collect collectionPaths resources)
