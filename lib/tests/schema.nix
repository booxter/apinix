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
      checkReferences =
        settings:
        import ../references.nix {
          inherit lib settings;
          inherit (model) sections;
          files = declaration.resourceFiles or { };
        } model.resources;
    in
    rec {
      settings = lib.mapAttrs (name: evaluate (option model.sections.${name}.settings)) (
        declaration.settings or { }
      );
      settingsFiles =
        if declaration ? settingsFiles then
          evaluate (import ../settings-files.nix {
            inherit lib;
          } model.sections settings) declaration.settingsFiles
        else
          { };
      resources = checkReferences settings (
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
        settingsFiles = { };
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
