{ lib }:
let
  evaluate = import ./evaluate.nix { inherit lib; };
  option = import ../options.nix { inherit lib; };
  collection = import ../collection-option.nix { inherit lib; };
  sample = import ./sample.nix;

  checkSection =
    section:
    let
      settings = sample section.settings;
    in
    evaluate (option section.settings) settings == settings;

  checkCollection =
    name: definition:
    let
      key =
        lib.findFirst (candidate: builtins.match definition.pattern candidate != null)
          (throw "No sample identity for ${name}")
          [
            "sample"
            "/sample"
            "0123456789abcdef0123456789abcdef"
          ];
      # The implementation fixtures separately exercise private fields.
      entry = removeAttrs (sample definition.settings) (
        lib.optional (definition ? variant.secrets) definition.variant.secrets
      );
      declared =
        if definition.keyed or false then
          entry
        else if definition.ordered or false then
          [ entry ]
        else
          { ${key} = entry; };
    in
    evaluate (collection name definition) declared == declared;

  checkFile =
    file:
    let
      model = builtins.fromJSON (builtins.readFile file);
    in
    builtins.all checkSection (builtins.attrValues model.sections)
    && lib.all lib.id (lib.mapAttrsToList checkCollection model.resources);
in
directory:
builtins.all checkFile (
  builtins.filter (lib.hasSuffix ".json") (lib.filesystem.listFilesRecursive directory)
)
