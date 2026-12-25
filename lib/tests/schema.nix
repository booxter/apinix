{ lib, directory }:
let
  model = builtins.fromJSON (builtins.readFile (directory + "/model.json"));
  cases = builtins.fromJSON (builtins.readFile (directory + "/cases.json"));
  evaluate = import ./evaluate.nix { inherit lib; };
  option = import ../options.nix { inherit lib; };
  collection = import ../collection-option.nix { inherit lib; };
  sample = import ./sample.nix;
  accepts =
    declaration:
    let
      settings = lib.mapAttrs (name: evaluate (option model.sections.${name}.settings)) (
        declaration.settings or { }
      );
      resources = lib.mapAttrs (name: evaluate (collection name model.resources.${name})) (
        declaration.resources or { }
      );
    in
    (builtins.tryEval (builtins.deepSeq [ settings resources ] true)).success;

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

  check =
    case:
    if accepts case.declaration == case.valid then
      true
    else
      throw "nixos ${directory}: ${case.name}: expected ${if case.valid then "accept" else "reject"}";
in
assert builtins.all checkSection (builtins.attrValues model.sections);
assert lib.all lib.id (lib.mapAttrsToList checkCollection model.resources);
builtins.all check cases
