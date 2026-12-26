{ pkgs, module }:
let
  key = "apinix-radarr-test-key";
  keyFile = pkgs.writeText "test-api-key" key;
in
pkgs.testers.runNixOSTest {
  name = "apinix-radarr-periodic";
  containers.machine = {
    imports = [
      module
      (import ../../../nix/checks/service.nix ./periodic.py)
    ];
    systemd.tmpfiles.rules = [ "C /run/key 0600 root root - ${keyFile}" ];
    systemd.timers.apinix-radarr.timerConfig.AccuracySec = "100ms";
    apinix.reconcileInterval = "2s";
    services.radarr = {
      enable = true;
      settings.auth.apiKey = key;
      apinix = {
        enable = true;
        apiKeyFile = "/run/key";
        settings.ui.enableColorImpairedMode = true;
      };
    };
  };
  testScript = ''
    machine.wait_for_unit("multi-user.target")
    machine.wait_for_unit("apinix-radarr.timer")
    machine.succeed("python /etc/apinix-test/test.py")
  '';
}
