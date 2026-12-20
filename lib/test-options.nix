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
  evaluateSection =
    section: settings:
    (lib.evalModules {
      modules = [
        {
          options.settings = import ./options.nix { inherit lib; } section.settings;
        }
        { config = { inherit settings; }; }
      ];
    }).config.settings;

  values = import ./test-values.nix;
  checkSection =
    section:
    let
      settings = builtins.mapAttrs (_: field: builtins.head (values field)) section.settings.properties;
    in
    evaluateSection section settings == settings;

  checkSchema =
    file:
    let
      model = builtins.fromJSON (builtins.readFile file);
    in
    builtins.all checkSection (builtins.attrValues model.sections);

  schemas = builtins.filter (lib.hasSuffix ".json") (
    lib.filesystem.listFilesRecursive ../services/servarr/schemas
  );

  evaluate = evaluateSection schema.sections.mediamanagement;
  rejected =
    settings:
    let
      result = evaluate settings;
    in
    !(builtins.tryEval (builtins.deepSeq result true)).success;

  declared = {
    copyUsingHardlinks = false;
    recycleBin = "";
    recycleBinCleanupDays = 0;
    fileDate = "cinemas";
  };
in
assert builtins.all checkSchema schemas;
assert evaluate { } == { };
assert evaluate (declared // { chmodFolder = null; }) == declared;
assert rejected { fileDate = "never"; };
assert rejected { copyUsingHardlinks = 1; };
assert rejected { recycleBinCleanupDays = 2147483648; };
assert rejected { id = 1; };
runCommand "check-settings-options" { } "touch $out"
