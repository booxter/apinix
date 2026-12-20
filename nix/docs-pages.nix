{
  pkgs,
  module,
  services,
}:
let
  inherit (pkgs) lib;
  inventory = import ./options-doc.nix { inherit pkgs module services; };
  families = lib.concatMapAttrs (
    family: service: builtins.mapAttrs (_: _: family) (service.releases pkgs)
  ) services;
  render = import ./reference.nix lib;
  title = lib.strings.toSentenceCase;
  servicePath = name: "services/${name}.md";
  optionPath = api: "options/${api.name}/v${toString api.version}.md";

  servicePage =
    name: apis:
    let
      family = families.${name};
      example = services.${family}.docs + "/examples/${name}.nix";
      row =
        api:
        let
          version = "v${toString api.version}";
          status =
            if api.isDefault then
              "Default"
            else if api.tested then
              "Tested"
            else
              "Untested";
        in
        "| [${version} options](../${optionPath api}) | ${api.schema.version} | ${status} |";
    in
    ''
      # ${title name}

      [Import Apinix](../getting-started.md) first. Save this module as
      `${name}.nix` and change the key file path to match your machine.

      ```nix
      ${lib.removeSuffix "\n" (builtins.readFile example)}
      ```

      After rebuilding, run `sudo apinix-${name}-preview` to check the result.

      [More ${title family} examples](../guides/${family}.md)

      ## NixOS options

      | API | Package version | Status |
      | --- | --- | --- |
      ${lib.concatMapStringsSep "\n" row apis}
    '';

  pagesFor =
    name: apis:
    {
      "${servicePath name}" = servicePage name apis;
    }
    // builtins.listToAttrs (map (api: lib.nameValuePair (optionPath api) (render api)) apis);
in
{
  pages =
    lib.concatMapAttrs pagesFor inventory
    // lib.mapAttrs' (
      family: service:
      lib.nameValuePair "guides/${family}.md" (builtins.readFile (service.docs + "/guide.md"))
    ) services
    // {
      "index.md" =
        builtins.readFile ../docs/index.md
        + "\n"
        + lib.concatStringsSep "\n" (
          lib.mapAttrsToList (name: _: "- [${title name}](${servicePath name})") inventory
        );
    };
  guides = lib.mapAttrsToList (family: _: {
    "${title family} examples" = "guides/${family}.md";
  }) services;
  navigation = [
    {
      Services = lib.mapAttrsToList (name: _: { "${title name}" = servicePath name; }) inventory;
    }
    {
      "NixOS options" = lib.concatLists (
        lib.mapAttrsToList (
          name: apis:
          map (api: {
            "${title name} v${toString api.version}" = optionPath api;
          }) apis
        ) inventory
      );
    }
  ];
}
