{
  python3,
  lib,
  ruff,
}:
python3.pkgs.buildPythonApplication {
  meta.mainProgram = "apinix";
  pname = "apinix";
  version = "0.1.0";
  pyproject = true;
  src = lib.fileset.toSource {
    root = ./.;
    fileset = lib.fileset.unions [
      ./src
      ./tests
      ./pyproject.toml
    ];
  };
  build-system = [ python3.pkgs.setuptools ];
  dependencies = with python3.pkgs; [
    httpx
    jsonschema
  ];
  __darwinAllowLocalNetworking = true;
  nativeCheckInputs = with python3.pkgs; [
    pytest-httpserver
    mypy
    types-jsonschema
    pytestCheckHook
    pytest-cov
    ruff
  ];
  preCheck = ''
    ruff check src tests
    mypy src tests
  '';
  pytestFlags = [
    "--cov=apinix"
    "--cov-fail-under=85"
  ];
}
