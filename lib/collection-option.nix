{ lib }:
resource: definition:
let
  identity = lib.concatStringsSep " and " (lib.toList definition.identity);
  entry = import ./options.nix {
    inherit lib;
    implementations = definition.implementations or { };
  } definition.settings;
in
lib.mkOption {
  type = lib.types.attrsOf entry.type;
  default = { };
  description = "Manage ${resource} entries by ${identity}.";
  apply = lib.mapAttrs (
    key: fields:
    if builtins.match definition.pattern key == null then
      throw "Invalid ${resource} ${identity} '${key}', expected ${definition.pattern}"
    else
      entry.apply fields
  );
}
