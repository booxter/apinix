pkgs:
let
  tools = with pkgs; [
    nixfmt-tree
    statix
    ruff
  ];
in
{
  devShells.default = pkgs.mkShell { packages = tools; };

  formatter = pkgs.writeShellApplication {
    name = "apinix-format";
    runtimeInputs = tools;
    text = ''
      treefmt --tree-root "$PWD" .
      statix check
      ruff format
      ruff check
    '';
  };

  lint = pkgs.runCommand "apinix-lint" { nativeBuildInputs = tools; } ''
    cp -R ${../.} source
    chmod -R u+w source
    cd source
    export HOME="$TMPDIR"
    treefmt --tree-root "$PWD" --fail-on-change .
    statix check
    ruff format --no-cache --check
    ruff check --no-cache
    touch "$out"
  '';
}
