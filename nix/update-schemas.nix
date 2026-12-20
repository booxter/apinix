{ pkgs, schemas }:
name:
let
  sync = { package, directory, ... }: ''
    # Only replace generated files in the selected artifact directory.
    rsync -rcp --mkpath --chmod=u+w --delete \
      --include='*/' --include='openapi.json' --include='routes.json' --include='stores.json' --include='templates.json' \
      --include='settings.json' --include='models/*.json' --include='schema.json' --include='v[0-9]*.json' --exclude='*' \
      ${package}/ ${pkgs.lib.escapeShellArg directory}/
  '';
  commands =
    schema:
    pkgs.lib.optionalString (name != "update-schemas") (sync schema.upstream)
    + pkgs.lib.optionalString (schema ? translate && name != "update-upstream") (
      # The combined update must translate the fresh capture.
      sync (
        if name == "update" then
          schema
          // {
            package = schema.translate schema.packageVersion schema.upstream.package;
          }
        else
          schema
      )
    );
in
pkgs.writeShellApplication {
  inherit name;
  runtimeInputs = [ pkgs.rsync ];
  text = pkgs.lib.concatMapStringsSep "\n" commands (builtins.attrValues schemas);
}
