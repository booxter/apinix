{ lib, directory }:
let
  model = builtins.fromJSON (builtins.readFile (directory + "/model.json"));
  cases = builtins.fromJSON (builtins.readFile (directory + "/cases.json"));
  evaluate = import ./evaluate.nix { inherit lib; };
  option = import ../options.nix { inherit lib; };
  resourceOption = import ../resources.nix { inherit lib; };
  evaluateDeclaration =
    declaration:
    let
      checkReferences = import ../references.nix {
        inherit lib;
        files = declaration.resourceFiles or { };
      } model.resources;
    in
    {
      settings = lib.mapAttrs (name: evaluate (option model.sections.${name}.settings)) (
        declaration.settings or { }
      );
      resources = checkReferences (
        lib.mapAttrs (name: evaluate (resourceOption name model.resources.${name})) (
          declaration.resources or { }
        )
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
      // (case.normalized or case.declaration);
      actual = evaluateDeclaration case.declaration;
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
