{
  lib,
  runCommand,
  radarr,
}:
let
  versions = import ./versions.nix { inherit lib; } {
    directory = ../services/servarr/schemas/radarr;
    packageVersion = radarr.version;
  };
  schema = builtins.fromJSON (builtins.readFile (versions.schemaFile versions.default));
  evaluateOption =
    option: settings:
    (lib.evalModules {
      modules = [
        {
          options.settings = option;
        }
        { config = { inherit settings; }; }
      ];
    }).config.settings;

  evaluateSection = section: evaluateOption (import ./options.nix { inherit lib; } section.settings);
  evaluateTags = evaluateOption (
    import ./collection-option.nix { inherit lib; } "tag" schema.resources.tag
  );
  nested = evaluateSection {
    settings.properties.items = {
      type = "array";
      items = {
        type = "object";
        properties = {
          name.type = "string";
          allowed.type = "boolean";
        };
      };
    };
  };
  values = import ./test-values.nix;
  sample =
    field:
    if field == true then
      "sample"
    else if field.type == "array" then
      [ (sample field.items) ]
    else if field.type == "object" && field ? properties then
      builtins.mapAttrs (_: sample) field.properties
    else if field.type == "object" then
      { example = sample field.additionalProperties; }
    else
      builtins.head (values field);

  checkSection =
    section:
    let
      settings = sample section.settings;
    in
    evaluateSection section settings == settings;

  checkSchema =
    file:
    let
      model = builtins.fromJSON (builtins.readFile file);
    in
    builtins.all checkSection (
      builtins.attrValues model.sections ++ builtins.attrValues model.resources
    );

  schemas = builtins.filter (lib.hasSuffix ".json") (
    lib.filesystem.listFilesRecursive ../services/servarr/schemas
  );

  evaluate = evaluateSection schema.sections.mediamanagement;
  rejects =
    evaluator: settings:
    let
      result = evaluator settings;
    in
    !(builtins.tryEval (builtins.deepSeq result true)).success;
  rejected = rejects evaluate;

  declared = {
    copyUsingHardlinks = false;
    recycleBin = "";
    recycleBinCleanupDays = 0;
    fileDate = "cinemas";
  };
in
assert builtins.all checkSchema schemas;
assert nested { items = [ { allowed = false; } ]; } == { items = [ { allowed = false; } ]; };
assert rejects nested { items = [ { allowed = "yes"; } ]; };
assert evaluateTags { anime-1 = { }; } == { anime-1 = { }; };
assert rejects evaluateTags { Mixed = { }; };
assert rejects evaluateTags { anime.label = "another"; };
assert evaluate { } == { };
assert evaluate (declared // { chmodFolder = null; }) == declared;
assert rejected { fileDate = "never"; };
assert rejected { copyUsingHardlinks = 1; };
assert rejected { recycleBinCleanupDays = 2147483648; };
assert rejected { id = 1; };
runCommand "check-settings-options" { } "touch $out"
