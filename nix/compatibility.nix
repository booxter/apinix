{
  lib,
  services,
  schemas,
  pins,
}:
let
  describe =
    name: version: pin:
    let
      schema = schemas.${name};
      inherit (schema) family;
      implementation = schema.implementation version;
      skip = builtins.elem version (services.${family}.skipPackageChecks.${name} or [ ]);
      labels =
        lib.optional (implementation != null) "implementation/${implementation}"
        ++ lib.mapAttrsToList (tool: release: "${tool}/${release}") (pin.compatibility or { })
        ++ lib.optional skip "skip-package-checks";
    in
    {
      inherit name version family;
      inherit labels;
    };

  releases = lib.concatLists (lib.mapAttrsToList (name: lib.mapAttrsToList (describe name)) pins);
  lines =
    release:
    map (label: {
      key = "${release.name}  ${label}";
      inherit (release) version;
    }) (if release.labels == [ ] then [ "default" ] else release.labels);
  groups = lib.groupBy (row: row.key) (lib.concatMap lines releases);
  line =
    key: rows:
    let
      versions = lib.sort lib.versionOlder (map (row: row.version) rows);
    in
    "${key}  ${lib.concatStringsSep " " versions}";
in
{
  report = lib.concatStringsSep "\n" (lib.mapAttrsToList line groups);
}
