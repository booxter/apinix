{
  lib,
  linkFarm,
  callPackage,
  python3,
}:
let
  build = callPackage ./build.nix { };
  py = python3.pkgs;
  core = build {
    root = ./core;
    dependencies = [ py.msgspec ];
  };
  runtime = build {
    root = ./runtime;
    dependencies = [
      core
      py.httpx
      py.jsonschema
    ];
    checkInputs = [
      py.pytest-httpserver
      py.types-jsonschema
    ];
  };
  schema = build {
    root = ./schema;
    dependencies = [
      core
      py.openapi-pydantic
      py.pydantic
    ];
  };

  families = import ../services;
  adapters = lib.mapAttrs (
    _: family:
    build (
      family.python
      // {
        dependencies = [ core ];
        # Each adapter tests both optional dependency groups.
        checkInputs = [
          runtime
          schema
          py.pytest-httpserver
        ];
      }
    )
  ) families;

  plugins = builtins.attrValues adapters;
  scripts = lib.concatMap (package: package.scripts) plugins;
  environments = {
    runtime = python3.withPackages (_: [ runtime ] ++ plugins);
    schema = python3.withPackages (_: [ schema ] ++ plugins);
  };

  # Adapter commands depend on the runtime extra. Keep them out of discovery.
  commands =
    component: mainProgram: extra: excluded:
    let
      link = name: {
        name = "bin/${name}";
        path = "${environments.${component}}/bin/${name}";
      };
    in
    (linkFarm mainProgram (map link ([ mainProgram ] ++ extra))).overrideAttrs {
      meta = { inherit mainProgram; };
      disallowedRequisites = excluded;
    };
in
{
  inherit environments;
  runtime = commands "runtime" "apinix" scripts [
    schema
    py.pydantic
    py.openapi-pydantic
  ];
  schema = commands "schema" "apinix-schema" [ ] [ runtime ];
  development = python3.withPackages (
    _:
    [
      runtime
      schema
      py.pytest
      py.pytest-httpserver
      py.coverage
      py.types-jsonschema
    ]
    ++ plugins
  );
  checkEnv = lib.concatMapAttrs (_: family: family.python.checkEnv or { }) families;
}
