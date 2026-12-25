{
  lib,
  python3,
  ruff,
  ty,
}:
{
  root,
  local,
  version,
  checkEnv ? { },
  catalog ? { },
}:
let
  metadata = builtins.fromTOML (builtins.readFile (root + "/pyproject.toml"));
  inherit (metadata) project;
  # Projects use unversioned distribution names available in the pinned package set.
  packages = python3.pkgs // local;
  inputs = map (name: packages.${name});
  extras = lib.mapAttrs (_: inputs) (project.optional-dependencies or { });
  testInputs =
    inputs (metadata.dependency-groups.test or [ ]) ++ lib.concatLists (builtins.attrValues extras);
  package = lib.replaceStrings [ "-" ] [ "_" ] project.name;
  tests = builtins.pathExists (root + "/tests");
  paths = "src" + lib.optionalString tests " tests";
in
python3.pkgs.buildPythonPackage {
  pname = project.name;
  inherit version;
  dependencies = inputs project.dependencies;
  pyproject = true;
  src = lib.fileset.toSource {
    inherit root;
    fileset = lib.fileset.unions (
      [
        (root + "/pyproject.toml")
        (root + "/src")
      ]
      ++ lib.optional tests (root + "/tests")
    );
  };
  postPatch = ''
    cp ${builtins.toFile "VERSION" version} VERSION
  ''
  + lib.optionalString (catalog != { }) ''
    mkdir -p src/${package}/catalog
    cp ${builtins.toFile "catalog.json" (builtins.toJSON catalog)} src/${package}/catalog/index.json
    ${lib.concatMapStringsSep "\n" (name: ''
      cp -R ${root + "/../schemas/${name}"} src/${package}/catalog/${name}
    '') (builtins.attrNames catalog)}
    echo 'graft src/${package}/catalog' >> MANIFEST.in
  '';
  build-system = inputs metadata.build-system.requires;
  passthru = {
    inherit extras testInputs;
    moduleName = package;
    scripts = project.scripts or { };
    entryPoints = project.entry-points or { };
  };
  pythonImportsCheck = [ package ];
  env = checkEnv;
  __darwinAllowLocalNetworking = tests;
  nativeCheckInputs = [
    ruff
    ty
  ]
  ++ lib.unique testInputs;
  checkPhase = ''
    ruff check --config ${../ruff.toml} ${paths}
    # Empty values often mean the same as None. JSON containers retain
    # unknown element types after isinstance checks.
    ty check --extra-search-path src --extra-search-path ${./testing/src} --error all \
      --ignore truthiness-test-of-none-union \
      --ignore unsound-return \
      ${paths}
  ''
  + lib.optionalString tests ''
    export PYTHONPATH="${./testing/src}:$PYTHONPATH"
    pytest tests
  '';
}
