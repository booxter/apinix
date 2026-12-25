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
  # A shared CLI can outlive any one application using it.
  validate =
    family: service:
    let
      definitions = lib.concatLists (
        lib.mapAttrsToList (
          tool: directory:
          map (version: "${tool}/${version}") (
            import ../../lib/package-versions.nix { inherit lib; } directory
          )
        ) (service.compatibility or { })
      );
      declared = definitions ++ map (id: "implementation/${id}") (service.implementations or [ ]);
      selected = builtins.filter (release: release.family == family) releases;
      used = lib.unique (lib.concatMap (release: release.labels) selected);
      stale = lib.subtractLists used declared;
      unknown = lib.subtractLists (declared ++ [ "skip-package-checks" ]) used;
      exceptions = lib.concatLists (
        lib.mapAttrsToList (
          name: versions:
          map (version: "${name} ${version}") (
            builtins.filter (
              version: !(builtins.hasAttr version (pins.${name} or { })) || schemas.${name}.family != family
            ) versions
          )
        ) (service.skipPackageChecks or { })
      );
    in
    map (label: "${family}: unused ${label}") stale
    ++ map (label: "${family}: unknown ${label}") unknown
    ++ map (label: "${family}: stale package check exception for ${label}") exceptions;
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
  errors = lib.concatLists (lib.mapAttrsToList validate services);
  report = lib.concatStringsSep "\n" (lib.mapAttrsToList line groups);
}
