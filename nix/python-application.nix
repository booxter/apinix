{
  lib,
  formats,
  python3,
  ruff,
  ty,
}:
{
  name,
  root,
  dependencies,
  checkInputs ? [ ],
  localNetworking ? false,
}:
let
  services = import ../services;
  component = baseNameOf root;
  package = lib.replaceStrings [ "-" ] [ "_" ] name;
  familyOptions =
    key: lib.concatMapAttrs (_: service: service.python.${component}.${key} or { }) services;
  project = builtins.fromTOML (builtins.readFile (root + "/pyproject.toml"));
  metadata = (formats.toml { }).generate "pyproject.toml" (
    lib.recursiveUpdate project {
      project.scripts = familyOptions "scripts";
      project.entry-points."apinix.${component}" = lib.mapAttrs (
        family: _: "${package}.${family}"
      ) services;
    }
  );
  pythonFiles =
    path:
    lib.fileset.toSource {
      root = path;
      fileset = lib.fileset.fileFilter (file: file.hasExt "py") path;
    };
in
python3.pkgs.buildPythonApplication {
  pname = name;
  meta.mainProgram = name;
  version = "0.1.0";
  pyproject = true;
  src = lib.fileset.toSource {
    inherit root;
    fileset = lib.fileset.unions [
      (root + "/src")
      (root + "/tests")
    ];
  };
  postUnpack = ''
    cp ${../shared/contract.py} "$sourceRoot/src/${package}/contract.py"
    cp ${../ruff.toml} "$sourceRoot/ruff.toml"
    cp ${metadata} "$sourceRoot/pyproject.toml"
  ''
  + lib.concatMapStrings (
    family:
    let
      directory = ../services + "/${family}";
      shared = directory + "/shared.py";
    in
    ''
      cp -R ${pythonFiles (directory + "/${component}")} "$sourceRoot/src/${package}/${family}"
      cp -R ${pythonFiles (directory + "/tests/${component}")} "$sourceRoot/tests/${family}"
    ''
    + lib.optionalString (builtins.pathExists shared) ''
      chmod u+w "$sourceRoot/src/${package}/${family}"
      cp ${shared} "$sourceRoot/src/${package}/${family}/shared.py"
    ''
  ) (builtins.attrNames services);

  build-system = [ python3.pkgs.setuptools ];
  inherit dependencies;
  env = familyOptions "checkEnv";
  __darwinAllowLocalNetworking = localNetworking;
  nativeCheckInputs =
    with python3.pkgs;
    [
      pytestCheckHook
      pytest-cov
      ruff
      ty
    ]
    ++ checkInputs;
  preCheck = ''
    ruff check src tests
    # Resolve local imports against the assembled sources before the installed wheel.
    # Empty values often mean the same as None. JSON containers have unknown
    # element types until validated, even after narrowing with isinstance.
    ty check --extra-search-path src --error all \
      --ignore truthiness-test-of-none-union \
      --ignore unsound-return \
      src tests
  '';
  pytestFlags = [
    "--cov=${package}"
    "--cov-fail-under=85"
  ];
}
