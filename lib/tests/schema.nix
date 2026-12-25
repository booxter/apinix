{ lib, directory }:
let
  model = builtins.fromJSON (builtins.readFile (directory + "/model.json"));
  cases = builtins.fromJSON (builtins.readFile (directory + "/cases.json"));
  evaluate = import ./evaluate.nix { inherit lib; };
  option = import ../options.nix { inherit lib; };
  collection = import ../collection-option.nix { inherit lib; };

  evaluateDeclaration = declaration: {
    settings = lib.mapAttrs (name: evaluate (option model.sections.${name}.settings)) (
      declaration.settings or { }
    );
    resources = lib.mapAttrs (name: evaluate (collection name model.resources.${name})) (
      declaration.resources or { }
    );
  };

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
builtins.all check cases
