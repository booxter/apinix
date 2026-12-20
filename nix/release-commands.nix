{ pkgs, add }:
let
  inherit (pkgs) lib;
in
lib.genAttrs [ "list-releases" "check-releases" "update-releases" ] (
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
      report=$(nix-instantiate --eval --strict --json nix/multiverse.nix \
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
            ${lib.getExe add} "$service" --rev "$rev" "$version" </dev/null || status=1
          done <<< "$missing"
          exit "$status"
        fi
      ''}
    '';
  }
)
