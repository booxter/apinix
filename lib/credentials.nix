{ lib }:
{
  # The option generator and reference tables must offer the same file inputs.
  splitFields =
    fields:
    let
      fileOnly = lib.filterAttrs (_: field: field.type == "secret") fields;
      optionalFiles = lib.filterAttrs (_: field: field.type == "string" || field.type == "any") fields;
    in
    {
      inherit fileOnly optionalFiles;
      inlineFields = {
        type = "object";
        properties = removeAttrs fields (builtins.attrNames fileOnly);
      };
      fileFields = {
        type = "object";
        properties = lib.mapAttrs (_: _: {
          type = "string";
          pattern = "^/";
        }) (fileOnly // optionalFiles);
      };
    };

  collectPaths =
    schema:
    {
      settings,
      settingsFiles ? { },
      resources,
      resourceFiles ? { },
      ...
    }:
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
          layout = model.fieldLayout or { };
          entryPaths =
            entry:
            paths model.settings entry
            ++ lib.optionals (layout ? secrets) (builtins.attrValues (entry.${layout.secrets} or { }));
        in
        if model.fixedKeys or false then
          paths model.settings entries
        else
          lib.concatMap entryPaths (if builtins.isList entries then entries else builtins.attrValues entries);

      sectionPaths = name: paths schema.sections.${name}.settings;
    in
    lib.unique (
      collect sectionPaths settings
      ++ collect (_: files: lib.mapAttrsToList (_: file: file.path) files) settingsFiles
      ++ collect collectionPaths resources
      ++ lib.mapAttrsToList (_: file: file.path) resourceFiles
    );
}
