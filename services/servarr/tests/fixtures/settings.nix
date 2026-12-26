{
  lib,
  name,
  schema,
  application,
}:
let
  values = import ../../../../lib/tests/values.nix;

  # Prefer fields with a small, known set of legal values.
  priority =
    field:
    if field.type == "boolean" then
      0
    else if field ? enum then
      1
    else if field.type == "string" then
      3
    else
      2;

  fixture =
    section: spec:
    let
      fields = spec.settings.properties;
      candidates = lib.sortOn (key: priority fields.${key}) (builtins.attrNames fields);
      hasPair = key: builtins.length (values fields.${key}) >= 2;
      fallback = lib.findFirst hasPair (throw "No drift fixture for ${name}.${section}") candidates;
      field = application.preferred.${section} or fallback;
      pair = values fields.${field};

      # Also exercise version-specific and fractional settings when available.
      extra = builtins.intersectAttrs fields {
        headerColor = "gradient";
        seasonPackUpgradeThreshold = 87.5;
      };
      languages = builtins.intersectAttrs fields {
        uiLanguage = if name == "prowlarr" then "Français" else "French";
        movieInfoLanguage = "French";
        preferredMetadataLanguage = "French";
      };
    in
    {
      managed =
        extra
        // {
          ${field} = builtins.head pair;
        }
        // languages;
      drift = {
        ${field} = builtins.elemAt pair 1;
      }
      // lib.mapAttrs (_: _: if name == "prowlarr" then "en" else 1) languages;
    };
in
builtins.mapAttrs fixture schema.sections
