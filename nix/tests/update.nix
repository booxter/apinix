{ pkgs, schemas }:
let
  update = import ../update-schemas.nix { inherit pkgs schemas; } "update-schemas";
  schema = schemas.radarr;
in
pkgs.runCommand "check-release-update" { } ''
  mkdir -p ${schema.directory}/{sibling,${schema.packageVersion}}
  touch ${schema.directory}/sibling/schema.json
  touch ${schema.directory}/${schema.packageVersion}/old.json
  ${pkgs.lib.getExe update} radarr ${schema.packageVersion}
  test -f ${schema.directory}/sibling/schema.json
  diff -ru ${schema.package}/${schema.packageVersion} ${schema.directory}/${schema.packageVersion}
  test ! -e ${schemas.sonarr.directory}
  if ${pkgs.lib.getExe update} radarr unknown; then exit 1; fi
  touch "$out"
''
