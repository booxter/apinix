{ pkgs, inventory }:
let
  inherit (pkgs) lib;
  update =
    name:
    pkgs.writeShellApplication {
      inherit name;
      runtimeInputs = [ pkgs.nix ];
      text = ''
        if [[ ! -f nix/releases/maintain.nix ]]; then
          echo "Run ${name} from the Apinix checkout" >&2
          exit 1
        fi
        ${
          if name == "add-release" then
            ''
              if [[ $# -lt 3 || $# -gt 4 || "$2" != --rev || ! "$3" =~ ^[0-9a-f]{40}$ ]]; then
                echo "Usage: add-release <application> --rev <nixpkgs-commit> [expected-version]" >&2
                exit 1
              fi
              args=(--argstr service "$1" --argstr rev "$3" --argstr version "''${4:-}")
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
        result=$(nix build --impure --no-link --print-out-paths -f nix/releases/maintain.nix \
          --argstr action ${name} "''${args[@]}")
        exec "$result/bin/${name}"
      '';
    };
  updates = lib.genAttrs [ "update-upstream" "update-schemas" "update" "add-release" ] update;
  reports = lib.genAttrs [ "list-releases" "check-releases" "update-releases" ] (
    name:
    pkgs.writeShellApplication {
      inherit name;
      runtimeInputs = [
        pkgs.nix
        pkgs.jq
      ];
      text = ''
        if (( $# > 1 )); then
          echo "Usage: ${name} [application]" >&2
          exit 1
        fi
        report=$(nix-instantiate --eval --strict --json nix/releases/multiverse.nix \
          --argstr service "''${1:-}" --arg local ${lib.boolToString (name == "list-releases")})
        jq -r '.[] | [.name, .version, .status] | @tsv' <<< "$report"
        ${lib.optionalString (name == "check-releases") ''
          jq -e 'all(.[]; .status != "missing")' <<< "$report" >/dev/null
        ''}
        ${lib.optionalString (name == "update-releases") ''
          missing=$(jq -r '.[] | select(.status == "missing") | [.name, .rev, .version] | @tsv' <<< "$report")
          if [[ -n "$missing" ]]; then
            status=0
            while IFS=$'\t' read -r service rev version; do
              ${lib.getExe updates.add-release} "$service" --rev "$rev" "$version" </dev/null || status=1
            done <<< "$missing"
            exit "$status"
          fi
        ''}
      '';
    }
  );
in
updates
// reports
// {
  list-compatibility = pkgs.writeShellApplication {
    name = "list-compatibility";
    text = ''printf "%s\\n" ${lib.escapeShellArg inventory.report}'';
  };
}
