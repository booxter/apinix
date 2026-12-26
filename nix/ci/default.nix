let
  flake = builtins.getFlake (toString ../../.);
  inherit (flake.inputs.nixpkgs) lib;
  checks = flake.checks.x86_64-linux;

  shared = {
    validation = [
      "validation"
      "validation-cases"
      "validation-cli"
      "validation-json-schema"
      "validation-nixos"
    ];
    lint = [
      "lint"
      "actions"
    ];
    python = [
      "python-environments"
      "runtime"
      "runtime-coverage"
      "schema-coverage"
      "discovery-coverage"
    ];
    options = [
      "options"
      "reconciliation"
      "versions"
      "compatibility"
      "releases"
      "update"
      "servarr-options"
      "servarr-versions"
    ];
    docs = [
      "docs"
      "docs-browser"
      "docs-examples"
      "docs-openapi"
    ];
  };

  # New captures and integration tests get their own runners by default.
  members = groups: lib.concatLists (builtins.attrValues groups);
  names = builtins.attrNames checks;
  separate = lib.subtractLists (members shared) names;
  groups = shared // lib.genAttrs separate (name: [ name ]);
in
assert lib.assertMsg (
  builtins.sort builtins.lessThan (members groups) == names
) "Each Linux flake check must appear in exactly one CI group";
lib.mapAttrs (_: map (name: checks.${name})) groups
