{
  lib,
  python3,
  ruff,
}:
{
  name,
  root,
  dependencies,
  checkEnv ? { },
  checkInputs ? [ ],
  localNetworking ? false,
}:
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
      (root + "/pyproject.toml")
    ];
  };
  build-system = [ python3.pkgs.setuptools ];
  inherit dependencies;
  env = checkEnv;
  __darwinAllowLocalNetworking = localNetworking;
  nativeCheckInputs =
    with python3.pkgs;
    [
      mypy
      pytestCheckHook
      pytest-cov
      ruff
    ]
    ++ checkInputs;
  preCheck = ''
    ruff check src tests
    mypy src tests
  '';
  pytestFlags = [
    "--cov=${lib.replaceStrings [ "-" ] [ "_" ] name}"
    "--cov-fail-under=85"
  ];
}
