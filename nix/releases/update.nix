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
      source = if name != "update-schemas" then capture else ../../. + "/${schema.upstream.directory}";
    in
    lib.optionalString (name == "add-release" && builtins.elem version schema.versions) ''
      diff -qr ${capture}/${version} ${schema.upstream.directory}/${version}
    ''
    + lib.optionalString (name != "update-schemas") (sync version schema.upstream.directory capture)
    + lib.optionalString (schema ? translate && name != "update-upstream") (
      sync version schema.directory (schema.translate version source)
    )
    + lib.optionalString (name != "update-schemas") ''
      implementation=""
      ${lib.optionalString (schema.implementations != [ ]) ''
        implementation=$(cat ${capture}/implementation)
      ''}
      jq -S --arg implementation "$implementation" --arg app ${lib.escapeShellArg schema.name} --arg release ${lib.escapeShellArg version} \
        --argjson pin ${lib.escapeShellArg (builtins.toJSON schema.pin)} \
        '.[$app][$release] = ($pin + (if $implementation == "" then {} else {implementation: $implementation} end))' nix/releases.json > nix/releases.json.tmp
      mv nix/releases.json.tmp nix/releases.json
    '';
  application =
    schema:
    let
      versions = if name == "update-schemas" then schema.versions else [ schema.packageVersion ];
    in
    lib.concatMapStringsSep "\n" (commands schema) versions;
in
pkgs.writeShellApplication {
  inherit name;
  runtimeInputs = [
    pkgs.rsync
    pkgs.jq
    pkgs.diffutils
  ];
  text = lib.concatMapStringsSep "\n" application (builtins.attrValues schemas);
}
