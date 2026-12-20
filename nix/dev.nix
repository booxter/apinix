pkgs:
let
  python = pkgs.callPackage ../python { };
  tools = with pkgs; [
    nixfmt-tree
    statix
    ruff
  ];
in
{
  devShells.default = pkgs.mkShell {
    packages = tools ++ [
      pkgs.ty
      python.development
    ];
    env = python.checkEnv;
    # Use installed entry points with edits from the checkout.
    shellHook = ''
      for source in "$PWD"/python/*/src "$PWD"/services/*/python/src; do
        export PYTHONPATH="$source''${PYTHONPATH:+:$PYTHONPATH}"
      done
      unset source
    '';
  };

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
