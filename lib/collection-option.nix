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
    let
      values = entry.apply fields;
      duplicates = builtins.intersectAttrs (values.fields or { }) (values.secretFiles or { });
    in
    if builtins.match definition.pattern key == null then
      throw "Invalid ${resource} ${identity} '${key}', expected ${definition.pattern}"
    else if definition ? implementations && duplicates != { } then
      throw "${resource}.${key}: choose fields or secretFiles for ${lib.concatStringsSep ", " (builtins.attrNames duplicates)}"
    else
      values
  );
}
