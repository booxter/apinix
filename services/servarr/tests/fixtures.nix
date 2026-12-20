{ lib }:
name: schema:
let
  values = import ../../../lib/tests/values.nix;

  preferred = {
    # Lidarr derives includeAlbumTitle from the naming format.
    lidarr.naming = "renameTracks";
    # NixOS pins updateAutomatically and updateMechanism in the environment.
    sonarr.update = "branch";
  };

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
      field = preferred.${name}.${section} or fallback;
      pair = values fields.${field};

      # Also exercise version-specific and fractional settings when available.
      extra = builtins.intersectAttrs fields {
        headerColor = "gradient";
        seasonPackUpgradeThreshold = 87.5;
      };
    in
    {
      managed = extra // {
        ${field} = builtins.head pair;
      };
      drift.${field} = builtins.elemAt pair 1;
    };
in
builtins.mapAttrs fixture schema.sections
