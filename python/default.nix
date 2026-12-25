{
  lib,
  linkFarm,
  runCommand,
  callPackage,
  python3,
  adapterFamily ? null,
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
    if adapterFamily == null then configured else { ${adapterFamily} = configured.${adapterFamily}; };
  catalog = callPackage ./catalog.nix { };
  adapters = lib.mapAttrs (
    _: family:
    build (
      family.python
      // {
        catalog = catalog family;
      }
    )
  ) families;
  packages = [ core ] ++ builtins.attrValues engines ++ builtins.attrValues adapters;
  components = lib.mapAttrs (
    component: engine:
    let
      selected = lib.filterAttrs (_: plugin: plugin.entryPoints ? "apinix.${component}") adapters;
      plugins = builtins.attrValues selected;
      extras = lib.concatMap (plugin: plugin.extras.${component}) plugins;
    in
    {
      inherit engine selected plugins;
      adapterNames = builtins.attrNames selected;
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

  # Expose each adapter command alongside the entry point that owns it.
  scripts =
    component:
    lib.concatLists (
      lib.mapAttrsToList (
        family: plugin:
        let
          module = plugin.entryPoints."apinix.${component}".${family};
        in
        builtins.attrNames (
          lib.filterAttrs (
            _: target: lib.hasPrefix "${module}." target || lib.hasPrefix "${module}:" target
          ) plugin.scripts
        )
      ) components.${component}.selected
    );
  commands =
    component: excluded:
    let
      inherit (components.${component}) engine environment;
      mainProgram = engine.pname;
      link = name: {
        name = "bin/${name}";
        path = "${environment}/bin/${name}";
      };
    in
    (linkFarm mainProgram (map link ([ mainProgram ] ++ scripts component))).overrideAttrs {
      meta = { inherit mainProgram; };
      disallowedRequisites = excluded;
    };
in
{
  inherit build components adapters;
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
  runtime = commands "runtime" [
    engines.schema
    engines.discovery
    py.pydantic
    py.openapi-pydantic
  ];
  schema = commands "schema" [
    engines.runtime
    engines.discovery
  ];
  discovery = commands "discovery" [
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
