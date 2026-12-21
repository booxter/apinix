{
  pkgs,
  module,
  services,
  apis,
}:
let
  inherit (pkgs) lib;
  inventory = import ./options-doc.nix { inherit pkgs module services; };
  # API publication does not require a NixOS module or a translated schema.
  # Keep the current links while giving each package a permanent URL.
  forReleases =
    name: describe:
    let
      entry = alias: release: map (api: api // { inherit alias; }) (describe release);
      inherit (apis.${name}) current releases;
    in
    entry true current ++ lib.concatMap (entry false) (builtins.attrValues releases);

  documents = lib.mapAttrs (
    name: _:
    forReleases name (
      api:
      let
        files = builtins.readDir api.source;
        versions = lib.sort builtins.lessThan (
          lib.concatMap (
            file:
            let
              match = builtins.match "v([0-9]+)" file;
            in
            lib.optional (match != null) (lib.toInt (builtins.head match))
          ) (builtins.attrNames files)
        );
      in
      map
        (
          entry:
          entry
          // {
            inherit name;
            inherit (api)
              original
              packageVersion
              source
              package
              ;
            file = lib.optionalString (entry.version != null) "v${toString entry.version}/" + "openapi.json";
          }
        )
        (
          if inventory ? ${name} then
            inventory.${name} api.packageVersion
          else
            map (version: { inherit version; }) (if versions == [ ] then [ null ] else versions)
        )
    )
  ) apis;
  options = builtins.intersectAttrs inventory documents;
  allApis = lib.concatLists (builtins.attrValues documents);
  defaults = builtins.filter (api: api.alias) allApis;
  render = import ./reference.nix lib;
  title = lib.strings.toSentenceCase;
  servicePath = name: "services/${name}.md";
  location = api: api.name + lib.optionalString (!api.alias) "/${api.packageVersion}";
  optionPath =
    api:
    "options/${location api}/${if api.version == null then "index" else "v${toString api.version}"}.md";

  apiDirectory =
    api: "api/${location api}" + lib.optionalString (api.version != null) "/v${toString api.version}";

  apiPath = api: "${apiDirectory api}/index.md";
  discoveredPath = api: "${apiDirectory api}/discovered/index.md";
  apiTitle =
    api: title api.name + lib.optionalString (api.version != null) " v${toString api.version}";
  guideLink = api: "[Guide](/${servicePath api.name})";
  optionsLink = api: "[NixOS options](/${optionPath api})";
  upstreamLink = api: "[Upstream API](/${apiPath api})";
  referenceLink =
    api:
    lib.optionalString apis.${api.name}.current.original "${upstreamLink api} · "
    + "[Discovered API](/${discoveredPath api})";

  versionsFor =
    current: builtins.filter (api: location api == location current) documents.${current.name};
  recommended =
    choices:
    let
      last = lib.last choices;
      default = last.defaultVersion or last.version;
    in
    lib.findFirst (api: api.version == default) last choices;

  releasesFor =
    current:
    let
      names = builtins.attrNames apis.${current.name}.releases;
      release =
        packageVersion:
        versionsFor (
          current
          // {
            inherit packageVersion;
            alias = false;
          }
        );
    in
    map release (lib.reverseList (lib.sort lib.versionOlder names));

  versionLinks =
    path: current:
    let
      versions = versionsFor current;
      link =
        api:
        let
          label = "v${toString api.version}";
        in
        if api.version == current.version then "**${label}**" else "[${label}](/${path api})";
    in
    lib.optionalString (builtins.length versions > 1)
      " · API ${lib.concatMapStringsSep " / " link versions}";

  packageLinks =
    path: current:
    let
      link =
        choices:
        let
          target = recommended choices;
        in
        "[${target.packageVersion}](/${path target})";
    in
    "Package ${
      lib.concatMapStringsSep " · " link (releasesFor current)
    }\n{ .package-versions data-version=\"${current.packageVersion}\" }";

  sourceLinks =
    api:
    let
      document = builtins.fromJSON (builtins.readFile (api.source + "/${api.file}"));
      homepage = pkgs.${api.name}.meta.homepage or null;
      docs = if api.original then document.externalDocs.url or null else null;
    in
    lib.concatStringsSep " · " (
      [ ''[Download OpenAPI](openapi.json){ download="openapi.json" }'' ]
      ++ lib.optional (homepage != null) "[${title api.name} project](${homepage})"
      ++ lib.optional (docs != null) "[Documentation](${docs})"
    );

  apiPage =
    api: discovered:
    let
      label = if discovered then "Discovered API" else "Upstream API";
      path = if discovered then discoveredPath else apiPath;
      links =
        lib.optionals (inventory ? ${api.name}) [
          (guideLink api)
          (optionsLink api)
        ]
        ++ lib.optional api.original (if discovered then upstreamLink api else "**Upstream API**")
        ++ [ (if discovered then "**Discovered API**" else "[Discovered API](/${discoveredPath api})") ];
    in
    ''
      ---
      template: api.html
      title: ${apiTitle api} ${label}
      ---

      **${apiTitle api}** · ${lib.concatStringsSep " · " links}${versionLinks path api}

      ${packageLinks path api}

      ${sourceLinks api}
    '';

  servicePage =
    name: apis:
    let
      first = builtins.head apis;
      inherit (first) family;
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
        "| ${version} | ${status} | ${optionsLink api} · ${referenceLink api} |";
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

      ## Reference

      ${
        if first.version == null then
          "${optionsLink first} · ${referenceLink first}"
        else
          ''
            | API | Status | Reference |
            | --- | --- | --- |
            ${lib.concatMapStringsSep "\n" row apis}
          ''
      }
    '';

  pagesFor =
    name: apis:
    {
      "${servicePath name}" = servicePage name (builtins.filter (api: api.alias) apis);
    }
    // lib.mergeAttrsList (
      map (api: {
        "${optionPath api}" =
          render api "${guideLink api} · **NixOS options** · ${referenceLink api}${versionLinks optionPath api}\n\n${packageLinks optionPath api}";
      }) apis
    );

  referenceNav =
    path: entries:
    map (api: { "${apiTitle api}" = path api; }) (builtins.filter (api: api.alias) entries);
in
{
  specs = lib.mergeAttrsList (
    map (
      api:
      lib.optionalAttrs api.original {
        "${apiDirectory api}/openapi.json" = api.source + "/${api.file}";
      }
      // {
        "${apiDirectory api}/discovered/openapi.json" = "${api.package}/${api.file}";
      }
    ) allApis
  );
  pages =
    lib.concatMapAttrs pagesFor options
    // lib.mergeAttrsList (
      map (
        api:
        lib.optionalAttrs api.original {
          "${apiPath api}" = apiPage api false;
        }
        // {
          "${discoveredPath api}" = apiPage api true;
        }
      ) allApis
    )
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
        )
        + (
          "\n\n## Explore APIs\n\nBrowse API models extracted from application source code.\n\n"
          + lib.concatMapStringsSep "\n" (
            api:
            "- ${apiTitle api} · "
            + lib.optionalString api.original "${upstreamLink api} · "
            + "[Discovered API](/${discoveredPath api})"
          ) defaults
        );
    };
  guides = lib.mapAttrsToList (family: _: {
    "${title family} examples" = "guides/${family}.md";
  }) services;
  navigation = [
    {
      Services = lib.mapAttrsToList (name: _: { "${title name}" = servicePath name; }) inventory;
    }
    { "NixOS options" = referenceNav optionPath (lib.concatLists (builtins.attrValues options)); }
    { "Upstream API" = referenceNav apiPath (builtins.filter (api: api.original) allApis); }
    { "Discovered API" = referenceNav discoveredPath defaults; }
  ];
}
