{ pkgs }:
let
  inventory = import ../releases/multiverse.nix;
  pins.example = {
    "0".rev = "retained";
    "1".rev = "pinned";
  };
  multiverse = {
    at = channel: if channel == "older" then { } else { example.version = "2"; };
    releaseTips.current.rev = "stable";
    revisions = [
      {
        date = "2000-01-01";
        rev = "expired";
      }
      {
        date = "2099-01-01";
        rev = "unstable";
      }
    ];
    index.attrs.example = {
      "0" = 0;
      "1" = 1;
      "3" = 1;
    };
  };
  report = inventory {
    inherit pins multiverse;
    stable = [
      "older"
      "current"
    ];
  };
  local = inventory {
    inherit pins;
    local = true;
    multiverse = throw "Local listing must work offline";
  };
  row = version: status: rev: {
    name = "example";
    inherit version status rev;
  };
in
assert builtins.deepSeq local (builtins.length local == 2);
assert
  report == [
    (row "0" "retained" "retained")
    (row "1" "supported" "pinned")
    (row "2" "missing" "stable")
    (row "3" "missing" "unstable")
  ];
pkgs.runCommand "check-release-inventory" { } "touch $out"
