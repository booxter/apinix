{ pkgs, schemas }:
name:
let
  sync = { package, directory, ... }: ''
    # Only replace generated files in the selected artifact directory.
    rsync -rcp --mkpath --chmod=u+w --delete \
      --include='*/' --include='openapi.json' --include='stores.json' --include='templates.json' \
      --include='settings.json' --include='schema.json' --include='v[0-9]*.json' --exclude='*' \
      ${package}/ ${pkgs.lib.escapeShellArg directory}/
  '';
  commands =
    schema:
    if name == "update-schemas" then
      sync schema
    else if name == "update-upstream" then
      sync schema.upstream
    else
      # Use fresh inputs even when a new release is absent from the checkout.
      sync schema.upstream
      + sync {
        inherit (schema) directory;
        package = schema.translate schema.upstream.package;
      };
in
pkgs.writeShellApplication {
  inherit name;
  runtimeInputs = [ pkgs.rsync ];
  text = pkgs.lib.concatMapStringsSep "\n" commands (builtins.attrValues schemas);
}
