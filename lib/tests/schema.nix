{ lib }:
let
  evaluate = import ./evaluate.nix { inherit lib; };
  option = import ../options.nix { inherit lib; };
  sample = import ./sample.nix;

  checkSection =
    section:
    let
      settings = sample section.settings;
    in
    evaluate (option section.settings) settings == settings;

  checkFile =
    file:
    let
      model = builtins.fromJSON (builtins.readFile file);
    in
    builtins.all checkSection (
      builtins.attrValues model.sections ++ builtins.attrValues model.resources
    );
in
directory:
builtins.all checkFile (
  builtins.filter (lib.hasSuffix ".json") (lib.filesystem.listFilesRecursive directory)
)
