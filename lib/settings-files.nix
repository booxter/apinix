{ lib }:
sections: settings:
let
  runtimeFile = import ./runtime-file.nix { inherit lib; };
  fieldOption =
    key: field:
    let
      format = if field.type or null == "string" then "text" else "yaml";
    in
    lib.mkOption {
      type = lib.types.nullOr (runtimeFile format);
      default = null;
      description = "Private value for ``${key}``. A path alone selects ${format}.";
    };
  sectionOption =
    name: section:
    let
      fields = lib.filterAttrs (_: field: !(field ? secretFor)) section.settings.properties;
    in
    lib.mkOption {
      type = lib.types.submodule { options = lib.mapAttrs fieldOption fields; };
      default = { };
      apply =
        values:
        let
          files = lib.filterAttrs (_: file: file != null) values;
          overlap = builtins.intersectAttrs (settings.${name} or { }) files;
        in
        if overlap != { } then
          throw "Choose settings or settingsFiles for ${name}.${builtins.head (builtins.attrNames overlap)}"
        else
          files;
    };
in
lib.mkOption {
  type = lib.types.submodule { options = lib.mapAttrs sectionOption sections; };
  default = { };
  description = "Private section fields loaded at runtime.";
  apply = lib.filterAttrs (_: files: files != { });
}
