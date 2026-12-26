{ pkgs, runCommand }:
let
  system = pkgs.callPackage ./system.nix { };
  defaults = system { };
  periodic.policy.reconcileInterval = "15min";
  inherited = system periodic;
  overridden = system (periodic // { extra.reconcileInterval = "1h"; });
  optedOut = system (periodic // { extra.reconcileInterval = null; });
  optedIn = system { extra.reconcileInterval = "5min"; };
  interval = config: config.systemd.timers.apinix-radarr.timerConfig.OnUnitInactiveSec;
in
assert !(defaults.systemd.timers ? apinix-radarr);
assert interval inherited == "15min";
assert !(inherited.systemd.timers ? apinix-sonarr);
assert interval overridden == "1h";
assert interval optedIn == "5min";
assert !(optedOut.systemd.timers ? apinix-radarr);
assert builtins.elem "multi-user.target" optedOut.systemd.services.apinix-radarr.wantedBy;
runCommand "check-reconciliation" { } "touch $out"
