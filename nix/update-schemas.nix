{ pkgs, schemas }:
name:
let
  inherit (pkgs) lib;
  sync = version: directory: package: ''
    rsync -rcp --mkpath --chmod=u+w --delete \
      --include='*/' --include='*.json' --exclude='*' \
      ${package}/${version}/ ${lib.escapeShellArg "${directory}/${version}"}/
  '';
  commands =
    schema: version:
    let
      capture = schema.upstream.package;
      source = if name == "update" then capture else ../. + "/${schema.upstream.directory}";
    in
    lib.optionalString (name != "update-schemas") (sync version schema.upstream.directory capture)
    + lib.optionalString (schema ? translate && name != "update-upstream") (
      sync version schema.directory (schema.translate version source)
    );
  application =
    service: schema:
    let
      versions = if name == "update-schemas" then schema.versions else [ schema.packageVersion ];
    in
    lib.concatMapStringsSep "\n" (version: ''
      if [[ "''${1:-${service}}" == ${lib.escapeShellArg service} && "''${2:-${version}}" == ${lib.escapeShellArg version} ]]; then
        matched=true
        ${commands schema version}
      fi
    '') versions;
in
pkgs.writeShellApplication {
  inherit name;
  runtimeInputs = [ pkgs.rsync ];
  text = ''
    matched=false
    if (( $# <= 2 )); then
      ${lib.concatStringsSep "\n" (lib.mapAttrsToList application schemas)}
    fi
    if ! "$matched"; then
      echo "Expected ${name} [application [package-version]] with a known release" >&2
      exit 1
    fi
  '';
}
