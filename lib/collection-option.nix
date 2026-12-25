{
  lib,
  prefix ? [ ],
}:
resource: definition:
let
  identity = lib.concatStringsSep " and " (lib.toList definition.identity);
  variant = definition.variant or { };
  implementations = definition.implementations or { };
  optionsFor = import ./implementation-options.nix { inherit lib; };
  # A partial update may omit its implementation. Protect every field
  # that could be a secret until a specific template is selected.
  sensitive = lib.concatMapAttrs (_: fields: (optionsFor fields).fileOnly) implementations;
  path = prefix ++ [ resource ];
  validate = import ./validate.nix { inherit lib; };
  entry = import ./options.nix {
    inherit
      lib
      path
      variant
      implementations
      ;
  } definition.settings;
in
if definition.keyed or false then
  entry
else if definition.ordered or false then
  lib.mkOption {
    type = lib.types.listOf entry.type;
    default = [ ];
    description = "Manage ${resource} in order, matching by ${identity}.";
    apply = lib.imap0 (i: validate (path ++ [ (toString i) ]) definition.settings);
  }
else
  lib.mkOption {
    type = lib.types.attrsOf entry.type;
    default = { };
    description = "Manage ${resource} entries by ${identity}.";
    apply = lib.mapAttrs (
      key: fields:
      let
        values = validate (path ++ [ key ]) definition.settings fields;
        selected = values.${variant.discriminator} or null;
        inline = values.${variant.fields} or { };
        unsafe =
          if variant ? secrets && (selected == null || !(implementations ? ${selected})) then
            builtins.attrNames (builtins.intersectAttrs sensitive inline)
          else
            [ ];
        duplicates =
          if variant ? secrets then
            builtins.intersectAttrs inline (values.${variant.secrets} or { })
          else
            { };
      in
      if builtins.match definition.pattern key == null then
        throw "Invalid ${resource} ${identity} '${key}', expected ${definition.pattern}"
      else if unsafe != [ ] then
        throw "${resource}.${key}: use ${variant.secrets} for ${lib.concatStringsSep ", " unsafe}"
      else if duplicates != { } then
        throw "${resource}.${key}: choose ${variant.fields} or ${variant.secrets} for ${lib.concatStringsSep ", " (builtins.attrNames duplicates)}"
      else
        values
    );
  }
