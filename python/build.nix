{
  lib,
  python3,
  ruff,
  ty,
}:
{
  root,
  dependencies,
  checkInputs ? [ ],
  checkEnv ? { },
}:
let
  inherit (builtins.fromTOML (builtins.readFile (root + "/pyproject.toml"))) project;
  package = lib.replaceStrings [ "-" ] [ "_" ] project.name;
  tests = builtins.pathExists (root + "/tests");
  paths = "src" + lib.optionalString tests " tests";
in
python3.pkgs.buildPythonPackage {
  pname = project.name;
  inherit (project) version;
  inherit dependencies;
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
  build-system = [ python3.pkgs.setuptools ];
  passthru.scripts = builtins.attrNames (project.scripts or { });
  pythonImportsCheck = [ package ];
  env = checkEnv;
  __darwinAllowLocalNetworking = tests;
  nativeCheckInputs = [
    ruff
    ty
  ]
  ++ checkInputs
  ++ lib.optional tests python3.pkgs.pytest;
  checkPhase = ''
    ruff check --config ${../ruff.toml} ${paths}
    # Empty values often mean the same as None. JSON containers retain
    # unknown element types after isinstance checks.
    ty check --extra-search-path src --error all \
      --ignore truthiness-test-of-none-union \
      --ignore unsound-return \
      ${paths}
  ''
  + lib.optionalString tests ''
    pytest tests
  '';
}
