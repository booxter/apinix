{ pkgs }:
name:
pkgs.writeShellApplication {
  inherit name;
  runtimeInputs = [ pkgs.nix ];
  text = ''
    if [[ ! -f nix/maintain.nix ]]; then
      echo "Run ${name} from the Apinix checkout" >&2
      exit 1
    fi
    ${
      if name == "add-release" then
        ''
          if [[ $# != 3 || "$2" != --rev || ! "$3" =~ ^[0-9a-f]{40}$ ]]; then
            echo "Usage: add-release <application> --rev <nixpkgs-commit>" >&2
            exit 1
          fi
          args=(--argstr service "$1" --argstr rev "$3")
        ''
      else
        ''
          if (( $# > 2 )); then
            echo "Usage: ${name} [application [package-version]]" >&2
            exit 1
          fi
          args=(--argstr service "''${1:-}" --argstr version "''${2:-}")
        ''
    }
    result=$(nix build --impure --no-link --print-out-paths -f nix/maintain.nix \
      --argstr action ${name} "''${args[@]}")
    exec "$result/bin/${name}"
  '';
}
