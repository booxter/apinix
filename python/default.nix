{
  lib,
  linkFarm,
  runCommand,
  callPackage,
  python3,
  selectedFamily ? null,
  releaseVersion ? "0.0.0.dev0",
}:
let
  py = python3.pkgs;
  build =
    args:
    callPackage ./build.nix { } (
      args
      // {
        inherit local;
        version = releaseVersion;
      }
    );
  local = {
    apinix-core = core;
    apinix = engines.runtime;
    apinix-schema = engines.schema;
    apinix-discovery = engines.discovery;
  };
  core = build { root = ./core; };
  selectionEnv.APINIX_SELECTION = "${../lib/tests/version-selection.json}";
  engines = {
    runtime = build {
      root = ./runtime;
      checkEnv = selectionEnv;
    };
    schema = build { root = ./schema; };
    discovery = build { root = ./discovery; };
  };
  inherit (import ../services) configured;
  families =
    if selectedFamily == null then
      configured
    else
      { ${selectedFamily} = configured.${selectedFamily}; };
  catalog = callPackage ./catalog.nix { };
  familyPackages = lib.mapAttrs (
    _: family:
    build (
      family.python
      // {
        catalog = catalog family;
      }
    )
  ) families;
  packages = [ core ] ++ builtins.attrValues engines ++ builtins.attrValues familyPackages;

  # A command belongs to the component's entry point module or a submodule.
  scriptsFor =
    component: family: plugin:
    let
      module = plugin.entryPoints."apinix.${component}".${family};
      owns = _: target: lib.hasPrefix "${module}." target || lib.hasPrefix "${module}:" target;
    in
    builtins.attrNames (lib.filterAttrs owns plugin.scripts);

  components = lib.mapAttrs (
    component: engine:
    let
      selected = lib.filterAttrs (_: plugin: plugin.entryPoints ? "apinix.${component}") familyPackages;
      plugins = builtins.attrValues selected;
      extras = lib.concatMap (plugin: plugin.extras.${component}) plugins;
    in
    {
      inherit engine plugins;
      familyNames = builtins.attrNames selected;
      scripts = lib.concatLists (lib.mapAttrsToList (scriptsFor component) selected);
      environment = python3.withPackages (_: lib.unique ([ engine ] ++ plugins ++ extras));
      coverageModules = map (pkg: pkg.moduleName) (
        [
          engine
          core
        ]
        ++ plugins
      );
    }
  ) engines;

  commands =
    component: excluded:
    let
      mainProgram = component.engine.pname;
      link = name: {
        name = "bin/${name}";
        path = lib.getExe' component.environment name;
      };
    in
    (linkFarm mainProgram (map link ([ mainProgram ] ++ component.scripts))).overrideAttrs {
      meta = { inherit mainProgram; };
      disallowedRequisites = excluded;
    };
in
{
  inherit build components familyPackages;
  inherit (engines.runtime) version;
  wheels =
    let
      runtimePackages = [
        core
        engines.runtime
      ]
      ++ components.runtime.plugins;
    in
    runCommand "apinix-wheels-${releaseVersion}"
      {
        passthru.requirements = map (pkg: "${pkg.pname}==${releaseVersion}") runtimePackages;
      }
      ''
        mkdir "$out"
        ${lib.concatMapStringsSep "\n" (pkg: ''cp ${pkg.dist}/*.whl "$out/"'') runtimePackages}
      '';
  runtime = commands components.runtime [
    engines.schema
    engines.discovery
    py.pydantic
    py.openapi-pydantic
  ];
  schema = commands components.schema [
    engines.runtime
    engines.discovery
  ];
  discovery = commands components.discovery [
    engines.runtime
    engines.schema
    py.pydantic
    py.openapi-pydantic
  ];
  development = python3.withPackages (
    _: lib.unique (packages ++ [ py.coverage ] ++ lib.concatMap (pkg: pkg.testInputs) packages)
  );
  checkEnv = selectionEnv // lib.concatMapAttrs (_: family: family.python.checkEnv or { }) families;
}
