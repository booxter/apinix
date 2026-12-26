{
  pkgs,
  module,
  services,
  apis,
}:
let
  inherit (pkgs) lib;
  inventory = import ./options.nix { inherit pkgs module services; };
  # API publication does not require a NixOS module or a translated schema.
  # Keep the current links while giving each package a permanent URL.
  forReleases =
    name: describe:
    let
      entry = alias: release: map (api: api // { inherit alias; }) (describe release);
      inherit (apis.${name}) latest releases;
    in
    entry true latest ++ lib.concatMap (entry false) (builtins.attrValues releases);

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
  registry = lib.mapAttrs (
    name: entries:
    let
      describe = api: {
        id = lib.removePrefix "${name}/" (nav.versionPath api);
        inherit (api) packageVersion;
        apiVersion = api.version;
        upstream = api.original;
      };
    in
    {
      configured = options ? ${name};
      releases = map describe (lib.concatLists (nav.releasesFor (builtins.head entries)));
    }
  ) documents;
  nixosReference = import ./nixos.nix lib;
  cliReference = import ./cli.nix lib;
  title = lib.strings.toSentenceCase;
  nav = import ./navigation.nix {
    inherit
      lib
      apis
      documents
      options
      ;
  };
  pageTitle =
    api: view:
    title api.name
    + lib.optionalString (!api.alias) " ${api.packageVersion}"
    + lib.optionalString (api.version != null) " · API v${toString api.version}"
    + " · ${view}";

  sourceLinks =
    api:
    let
      document = builtins.fromJSON (builtins.readFile (api.source + "/${api.file}"));
      homepage = pkgs.${api.name}.meta.homepage or null;
      docs = if api.original then document.externalDocs.url or null else null;
    in
    lib.concatStringsSep " · " (
      [
        ''[Download OpenAPI](openapi.json){ download="openapi.json" }''
        ''[Availability](/api/${api.name}/availability.json){ download="availability.json" }''
      ]
      ++ lib.optional (homepage != null) "[${title api.name} project](${homepage})"
      ++ lib.optional (docs != null) "[Documentation](${docs})"
    );

  apiPage =
    api: discovered:
    let
      label = if discovered then "Discovered API" else "Upstream API";
      path = if discovered then nav.discoveredPath else nav.apiPath;
    in
    ''
      ---
      template: api.html
      title: ${pageTitle api label}
      ---

      **${title api.name}**

      ${nav.serviceTabs api path}

      ${sourceLinks api}
    '';

  examplesPage =
    api:
    let
      docs = services.${api.family}.docs;
      specific = docs + "/${api.name}.md";
    in
    ''
      # ${pageTitle api "Examples"}

      ${nav.serviceTabs api nav.examplesPath}

      ${builtins.readFile (docs + "/guide.md")}

      ${lib.optionalString (builtins.pathExists specific) (builtins.readFile specific)}
    '';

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
        "| [${version}](/${nav.optionPath api}) | ${status} |";
    in
    ''
      # ${
        if nav.overviewPath current == nav.servicePath name then
          title name
        else
          pageTitle current "Overview"
      }

      ${nav.serviceTabs current nav.overviewPath}

      ## Get started

      [Import Apinix](/getting-started.md) first. Save this module as
      `${name}.nix` and change the key file path to match your machine.

      ```nix
      --8<-- "examples/${family}/${name}.nix"
      ```

      After rebuilding, run `sudo apinix-${name}-preview` to check the result.

      ${lib.optionalString (current.version != null) ''
        ## Supported APIs

        Choose an API to see its NixOS options.

        | API | Status |
        | --- | --- |
        ${lib.concatMapStringsSep "\n" row (nav.versionsFor current)}
      ''}
    '';

  declarationPage =
    api:
    let
      apiFlag = lib.optionalString (api.version != null) " --api-version ${toString api.version}";
    in
    ''
      # ${pageTitle api "CLI config"}

      ${nav.serviceTabs api nav.declarationPath}

      [Download YAML](example.yaml) · [Download JSON Schema](schema.json)

      [Run Apinix](/standalone.md) with Docker, Python or Nix.
      The CLI reads YAML or JSON. Save this example as `${api.name}.yaml` and check it offline.

      ```yaml
      --8<-- "docs/${nav.declarationDir api}/example.yaml"
      ```

      ```sh
      apinix validate ${api.name} --config ${api.name}.yaml \
        --package-version ${api.packageVersion}${apiFlag} --strict
      ```

      Use the JSON Schema in your editor for field names and accepted values.

      ${(cliReference api.schema).markdown}
    '';

  pagesFor =
    _: entries:
    lib.mergeAttrsList (
      map (api: {
        "options/${nav.versionPath api}/fields.json" = builtins.toJSON (nixosReference api).inventory;
        "${nav.declarationDir api}/fields.json" = builtins.toJSON (cliReference api.schema).inventory;
        "${nav.examplesPath api}" = examplesPage api;
        "${nav.declarationPath api}" = declarationPage api;
        "${nav.overviewPath api}" = servicePage api;
        "${nav.optionPath api}" = (nixosReference api).markdown (pageTitle api "NixOS options") (
          nav.serviceTabs api nav.optionPath
        );
      }) entries
    );

in
{
  inherit registry;
  declarations = builtins.listToAttrs (
    map (
      api:
      let
        example = import (services.${api.family}.docs + "/examples/${api.name}.nix");
      in
      lib.nameValuePair (nav.declarationDir api) {
        inherit (api) name version packageVersion;
        config = builtins.intersectAttrs {
          settings = null;
          resources = null;
        } example.services.${api.name}.apinix;
      }
    ) (lib.concatLists (builtins.attrValues options))
  );
  specs = lib.mergeAttrsList (
    map (
      api:
      lib.optionalAttrs api.original {
        "${nav.apiDirectory api}/openapi.json" = api.source + "/${api.file}";
      }
      // {
        "${nav.apiDirectory api}/discovered/openapi.json" = "${api.package}/${api.file}";
      }
    ) allApis
  );
  pages =
    lib.concatMapAttrs pagesFor options
    // lib.concatMapAttrs (
      name: entries:
      lib.optionalAttrs (builtins.length registry.${name}.releases > 1) {
        "${nav.comparePath name}" = ''
          # Compare ${title name} versions

          [Back to ${title name}](/${nav.landingPage name entries})

          <div id="comparison">Enable JavaScript to compare versions.</div>
        '';
      }
    ) documents
    // lib.mergeAttrsList (
      map (
        api:
        lib.optionalAttrs api.original {
          "${nav.apiPath api}" = apiPage api false;
        }
        // {
          "${nav.discoveredPath api}" = apiPage api true;
        }
      ) allApis
    )
    // {
      "index.md" =
        builtins.readFile ../../docs/index.md
        + "\n"
        + lib.concatStringsSep "\n" (
          lib.mapAttrsToList (name: entries: "- [${title name}](${nav.landingPage name entries})") documents
        );
    };
  navigation = lib.mapAttrsToList (name: entries: {
    "${title name}" = nav.landingPage name entries;
  }) documents;
}
