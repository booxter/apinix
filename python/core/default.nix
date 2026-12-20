{
  python3,
  ruff,
  ty,
}:
python3.pkgs.buildPythonPackage {
  pname = "apinix-core";
  version = "0.1.0";
  pyproject = true;
  src = ./.;
  build-system = [ python3.pkgs.setuptools ];
  nativeCheckInputs = [
    ruff
    ty
  ];
  pythonImportsCheck = [ "apinix_core.contract" ];
  checkPhase = ''
    ruff check --config ${../../ruff.toml} src
    ty check --error all src
  '';
}
