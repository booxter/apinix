{ pkgs, schemas }:
let
  update = import ../releases/update.nix {
    inherit pkgs;
    schemas.radarr = schema // {
      versions = [ schema.packageVersion ];
    };
  } "update-schemas";
  schema = schemas.radarr;
in
pkgs.runCommand "check-release-update" { } ''
  mkdir -p ${schema.directory}/{sibling,${schema.packageVersion}}
  touch ${schema.directory}/sibling/schema.json
  touch ${schema.directory}/${schema.packageVersion}/old.json
  ${pkgs.lib.getExe update}
  test -f ${schema.directory}/sibling/schema.json
  diff -ru ${schema.package}/${schema.packageVersion} ${schema.directory}/${schema.packageVersion}
  test ! -e ${schemas.sonarr.directory}
  touch "$out"
''
