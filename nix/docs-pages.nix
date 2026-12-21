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
  render = import ./reference.nix lib;
  title = lib.strings.toSentenceCase;
  servicePath = name: "services/${name}.md";
  location = api: api.name + lib.optionalString (!api.alias) "/${api.packageVersion}";
  optionPath =
    api:
    "options/${location api}/${if api.version == null then "index" else "v${toString api.version}"}.md";

  apiDirectory =
    api: "api/${location api}" + lib.optionalString (api.version != null) "/v${toString api.version}";

  declarationDir =
    api:
    "declarations/${location api}"
    + lib.optionalString (api.version != null) "/v${toString api.version}";
  declarationPath = api: "${declarationDir api}/index.md";
  apiPath = api: "${apiDirectory api}/index.md";
  discoveredPath = api: "${apiDirectory api}/discovered/index.md";
  pageTitle =
    api: view:
    title api.name
    + lib.optionalString (!api.alias) " ${api.packageVersion}"
    + lib.optionalString (api.version != null) " · API v${toString api.version}"
    + " · ${view}";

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

  versionControls =
    path: current:
    let
      selector =
        label: value: choices: format:
        let
          link = api: "[${format api}](/${path api})";
        in
        "${label} ${lib.concatMapStringsSep " · " link choices}\n"
        + ''{ .version-choice data-label="${label}" data-version="${format value}" }'';
      target = choices: lib.findFirst (api: api.version == current.version) (recommended choices) choices;
      packages = map target (releasesFor current);
      versions = versionsFor current;
    in
    lib.concatStringsSep "\n\n" (
      [ (selector "Package" current packages (api: api.packageVersion)) ]
      ++ lib.optional (current.version != null) (
        selector "API" current versions (api: "v${toString api.version}")
      )
    );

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

  overviewPath =
    api:
    if api.alias && api.version == (recommended (versionsFor api)).version then
      servicePath api.name
    else
      "services/${location api}"
      + lib.optionalString (api.version != null) "/v${toString api.version}"
      + ".md";

  serviceNav =
    api: active:
    let
      tab =
        label: path:
        "[${label}](/${path api})"
        + lib.optionalString (path api == active api) ''{ aria-current="page" }'';
      tabs =
        lib.optionals (inventory ? ${api.name}) [
          (tab "Overview" overviewPath)
          (tab "NixOS options" optionPath)
          (tab "YAML / JSON" declarationPath)
        ]
        ++ lib.optional api.original (tab "Upstream API" apiPath)
        ++ [ (tab "Discovered API" discoveredPath) ];
    in
    ''
      <nav class="service-nav" aria-label="Service" markdown="1">

      ${versionControls active api}

      ${lib.concatStringsSep " " tabs}
      { .service-tabs }

      </nav>
    '';

  apiPage =
    api: discovered:
    let
      label = if discovered then "Discovered API" else "Upstream API";
      path = if discovered then discoveredPath else apiPath;
    in
    ''
      ---
      template: api.html
      title: ${pageTitle api label}
      ---

      **${title api.name}**

      ${serviceNav api path}

      ${sourceLinks api}
    '';

  exampleLinks =
    family:
    let
      guide = builtins.readFile (services.${family}.docs + "/guide.md");
      headings = builtins.filter (lib.hasPrefix "## ") (lib.splitString "\n" guide);
      link =
        heading:
        let
          label = lib.removePrefix "## " heading;
          anchor = lib.replaceStrings [ " " ] [ "-" ] (lib.toLower label);
        in
        "- [${label}](/guides/${family}.md#${anchor})";
    in
    lib.concatMapStringsSep "\n" link headings;

  servicePage =
    current:
    let
      inherit (current) family name;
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
        "| [${version}](/${optionPath api}) | ${status} |";
    in
    ''
      # ${if overviewPath current == servicePath name then title name else pageTitle current "Overview"}

      ${serviceNav current overviewPath}

      ## Get started

      [Import Apinix](/getting-started.md) first. Save this module as
      `${name}.nix` and change the key file path to match your machine.

      ```nix
      --8<-- "examples/${family}/${name}.nix"
      ```

      After rebuilding, run `sudo apinix-${name}-preview` to check the result.

      ## Examples

      ${exampleLinks family}

      ${lib.optionalString (current.version != null) ''
        ## Supported APIs

        Choose an API to see its NixOS options.

        | API | Status |
        | --- | --- |
        ${lib.concatMapStringsSep "\n" row (versionsFor current)}
      ''}
    '';

  declarationPage =
    api:
    let
      keys = fields: lib.concatMapStringsSep ", " (name: "`${name}`") (builtins.attrNames fields);
    in
    ''
      # ${pageTitle api "YAML / JSON"}

      ${serviceNav api declarationPath}

      [Download YAML](example.yaml) · [Download JSON Schema](schema.json)

      [Install Apinix](/standalone.md) with Python or Docker.
      Save this as `${api.name}.yaml` and check it offline.

      ```yaml
      --8<-- "docs/${declarationDir api}/example.yaml"
      ```

      ```sh
      apinix validate ${api.name} --config ${api.name}.yaml --package-version ${api.packageVersion}${
        lib.optionalString (api.version != null) " --api-version ${toString api.version}"
      } --strict
      ```

      Use the JSON Schema in your editor for field names and accepted values.

      ${lib.optionalString (api.schema.sections != { }) "**Settings** · ${keys api.schema.sections}"}

      ${lib.optionalString (api.schema.resources != { }) "**Resources** · ${keys api.schema.resources}"}
    '';

  pagesFor =
    _: entries:
    lib.mergeAttrsList (
      map (api: {
        "${declarationPath api}" = declarationPage api;
        "${overviewPath api}" = servicePage api;
        "${optionPath api}" = render api (pageTitle api "NixOS options") (serviceNav api optionPath);
      }) entries
    );

  landingPage =
    name: entries:
    if inventory ? ${name} then
      servicePath name
    else
      discoveredPath (recommended (builtins.filter (api: api.alias) entries));
in
{
  declarations = builtins.listToAttrs (
    map (
      api:
      let
        example = import (services.${api.family}.docs + "/examples/${api.name}.nix");
      in
      lib.nameValuePair (declarationDir api) {
        inherit (api) name version packageVersion;
        config = builtins.intersectAttrs {
          settings = null;
          resources = null;
        } example.apinix.${api.name};
      }
    ) (lib.concatLists (builtins.attrValues options))
  );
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
          lib.mapAttrsToList (name: entries: "- [${title name}](${landingPage name entries})") documents
        );
    };
  examples = lib.mapAttrsToList (family: _: {
    "${title family}" = "guides/${family}.md";
  }) services;
  navigation = lib.mapAttrsToList (name: entries: {
    "${title name}" = landingPage name entries;
  }) documents;
}
