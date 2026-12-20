{ pkgs, schemas }:
pkgs.writeShellApplication {
  name = "update-schemas";
  runtimeInputs = [ pkgs.rsync ];
  text = pkgs.lib.concatMapStringsSep "\n" (schema: ''
    rsync -rcp --chmod=u+w --delete \
      --include='*/' --include='schema.json' --include='v[0-9]*.json' --exclude='*' \
      ${schema.package}/ ${pkgs.lib.escapeShellArg schema.directory}/
  '') (builtins.attrValues schemas);
}
