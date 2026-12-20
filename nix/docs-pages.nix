{
  pkgs,
  module,
  services,
}:
let
  inherit (pkgs) lib;
  inventory = import ./options-doc.nix { inherit pkgs module services; };
  render = import ./reference.nix lib;
  title = lib.strings.toSentenceCase;
  servicePath = name: "services/${name}.md";
  optionPath =
    api:
    "options/${api.name}/${if api.version == null then "index" else "v${toString api.version}"}.md";

  apiDirectory =
    api: "api/${api.name}" + lib.optionalString (api.version != null) "/v${toString api.version}";

  apiPath = api: "${apiDirectory api}/index.md";
  apiTitle =
    api: title api.name + lib.optionalString (api.version != null) " v${toString api.version}";
  apiPage = api: ''
    ---
    template: api.html
    title: ${apiTitle api} API
    ---

    **${apiTitle api}**
  '';

  servicePage =
    name: apis:
    let
      inherit (builtins.head apis) family;
      row =
        api:
        let
          version = "v${toString api.version}";
          status =
            if api.version == api.defaultVersion then
              "Default"
            else if api.tested then
              "Tested"
            else
              "Untested";
        in
        "| [${version} options](../${optionPath api}) | ${status} |";
    in
    ''
      # ${title name}

      [Import Apinix](../getting-started.md) first. Save this module as
      `${name}.nix` and change the key file path to match your machine.

      ```nix
      --8<-- "examples/${family}/${name}.nix"
      ```

      After rebuilding, run `sudo apinix-${name}-preview` to check the result.

      [More ${title family} examples](../guides/${family}.md)

      ## NixOS options

      ${
        if (builtins.head apis).version == null then
          "[All options](../${optionPath (builtins.head apis)})"
        else
          ''
            | API | Status |
            | --- | --- |
            ${lib.concatMapStringsSep "\n" row apis}
          ''
      }
    '';

  pagesFor =
    name: apis:
    {
      "${servicePath name}" = servicePage name apis;
    }
    // lib.mergeAttrsList (
      map (api: {
        "${optionPath api}" = render api;
        "${apiPath api}" = apiPage api;
      }) apis
    );

  referenceNav =
    path:
    map (api: { "${apiTitle api}" = path api; }) (lib.concatLists (builtins.attrValues inventory));
in
{
  specs = builtins.listToAttrs (
    map (api: lib.nameValuePair "${apiDirectory api}/openapi.json" api.openapi) (
      lib.concatLists (builtins.attrValues inventory)
    )
  );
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
    { "NixOS options" = referenceNav optionPath; }
    { "Upstream API" = referenceNav apiPath; }
  ];
}
