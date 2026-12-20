{
  pkgs,
  services,
  module,
}:
let
  python = pkgs.python3.withPackages (p: [
    p.mkdocs
    p.mkdocs-material
  ]);
  config = pkgs.writeText "mkdocs.yml" (
    builtins.toJSON {
      INHERIT = "base.yml";
      nav = [
        { Home = "index.md"; }
      ];
    }
  );
in
pkgs.runCommand "apinix-docs" { nativeBuildInputs = [ python ]; } ''
  mkdir docs
  cp ${../docs}/mkdocs.yml base.yml
  cp ${config} mkdocs.yml
  cp ${../docs}/*.md docs/
  mkdocs build --strict --site-dir "$out"
''
