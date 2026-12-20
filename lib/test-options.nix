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
  evaluate =
    settings:
    (lib.evalModules {
      modules = [
        {
          options.settings = import ./options.nix { inherit lib; } schema.sections.mediamanagement.settings;
        }
        { config = { inherit settings; }; }
      ];
    }).config.settings;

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
assert evaluate { } == { };
assert evaluate (declared // { chmodFolder = null; }) == declared;
assert rejected { fileDate = "never"; };
assert rejected { copyUsingHardlinks = 1; };
assert rejected { recycleBinCleanupDays = 2147483648; };
assert rejected { id = 1; };
runCommand "check-settings-options" { } "touch $out"
