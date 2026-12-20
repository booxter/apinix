{ lib }:
resource: definition:
let
  identity = lib.concatStringsSep " and " (lib.toList definition.identity);
  variant = definition.variant or { };
  entry = import ./options.nix {
    inherit lib variant;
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
      duplicates =
        if variant ? secrets then
          builtins.intersectAttrs (values.${variant.fields} or { }) (values.${variant.secrets} or { })
        else
          { };
    in
    if builtins.match definition.pattern key == null then
      throw "Invalid ${resource} ${identity} '${key}', expected ${definition.pattern}"
    else if duplicates != { } then
      throw "${resource}.${key}: choose ${variant.fields} or ${variant.secrets} for ${lib.concatStringsSep ", " (builtins.attrNames duplicates)}"
    else
      values
  );
}
