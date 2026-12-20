{ lib }:
resource: definition:
let
  entry = import ./options.nix { inherit lib; } definition.settings;
in
lib.mkOption {
  type = lib.types.attrsOf entry.type;
  default = { };
  description = "Manage ${resource} entries by ${definition.identity}.";
  apply = lib.mapAttrs (
    key: fields:
    if builtins.match definition.pattern key == null then
      throw "Invalid ${resource} ${definition.identity} '${key}', expected ${definition.pattern}"
    else
      entry.apply fields
  );
}
