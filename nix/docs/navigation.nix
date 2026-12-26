{
  lib,
  apis,
  documents,
  options,
}:
let
  servicePath = name: "services/${name}.md";
  location = api: api.name + lib.optionalString (!api.alias) "/${api.packageVersion}";
  optionPath =
    api:
    "options/${location api}/${if api.version == null then "index" else "v${toString api.version}"}.md";

  versionPath =
    api: location api + lib.optionalString (api.version != null) "/v${toString api.version}";
  apiDirectory = api: "api/${versionPath api}";
  examplesPath = api: "examples/${versionPath api}/index.md";
  declarationDir = api: "declarations/${versionPath api}";
  declarationPath = api: "${declarationDir api}/index.md";
  apiPath = api: "${apiDirectory api}/index.md";
  discoveredPath = api: "${apiDirectory api}/discovered/index.md";
  comparePath = name: "compare/${name}/index.md";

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

  overviewPath =
    api:
    if api.alias && api.version == (recommended (versionsFor api)).version then
      servicePath api.name
    else
      "services/${versionPath api}.md";

  serviceTabs =
    api: active:
    let
      tab =
        label: path:
        "[${label}](/${path api})"
        + lib.optionalString (path api == active api) ''{ aria-current="page" }'';
      tabs =
        lib.optionals (options ? ${api.name}) [
          (tab "Overview" overviewPath)
          (tab "Examples" examplesPath)
          (tab "NixOS options" optionPath)
          (tab "CLI config" declarationPath)
        ]
        ++ lib.optional api.original (tab "Upstream API" apiPath)
        ++ [ (tab "Discovered API" discoveredPath) ]
        ++ lib.optional (
          builtins.length (lib.concatLists (releasesFor api)) > 1
        ) "[Compare](/${comparePath api.name}?to=${target}&view=${view}){ .compare-link }";
      target = versionPath (api // { alias = false; });
      view =
        if active api == declarationPath api then
          "declarations"
        else if active api == discoveredPath api then
          "discovered"
        else if active api == apiPath api then
          "upstream"
        else
          "options";
    in
    ''
      <nav class="service-nav" aria-label="Service" markdown="1">

      ${versionControls active api}

      ${lib.concatStringsSep " " tabs}
      { .service-tabs }

      </nav>
    '';

  landingPage =
    name: entries:
    if options ? ${name} then
      servicePath name
    else
      discoveredPath (recommended (builtins.filter (api: api.alias) entries));
in
{
  inherit
    servicePath
    optionPath
    apiDirectory
    examplesPath
    declarationDir
    declarationPath
    apiPath
    discoveredPath
    overviewPath
    landingPage
    versionsFor
    releasesFor
    versionPath
    comparePath
    serviceTabs
    ;
}
