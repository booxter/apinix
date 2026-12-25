{ lib, directory }:
let
  model = builtins.fromJSON (builtins.readFile (directory + "/model.json"));
  cases = builtins.fromJSON (builtins.readFile (directory + "/cases.json"));
  evaluate = import ./evaluate.nix { inherit lib; };
  option = import ../options.nix { inherit lib; };
  collection = import ../collection-option.nix { inherit lib; };
  sample = import ./sample.nix;
  evaluateDeclaration = declaration: {
    settings = lib.mapAttrs (name: evaluate (option model.sections.${name}.settings)) (
      declaration.settings or { }
    );
    resources = lib.mapAttrs (name: evaluate (collection name model.resources.${name})) (
      declaration.resources or { }
    );
  };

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
    let
      label = "nixos ${directory}: ${case.name}";
      expected = {
        settings = { };
        resources = { };
      }
      // case.declaration;
      actual = evaluateDeclaration expected;
      result = builtins.tryEval (builtins.deepSeq actual actual);
    in
    if result.success != case.valid then
      throw "${label}: expected ${if case.valid then "accept" else "reject"}"
    else if case.valid && result.value != expected then
      throw "${label}: option evaluation changed the declaration"
    else
      true;
in
assert builtins.all checkSection (builtins.attrValues model.sections);
assert lib.all lib.id (lib.mapAttrsToList checkCollection model.resources);
builtins.all check cases
