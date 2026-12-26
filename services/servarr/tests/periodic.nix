{ pkgs, module }:
let
  key = "apinix-radarr-test-key";
  keyFile = pkgs.writeText "test-api-key" key;
in
pkgs.testers.runNixOSTest {
  name = "apinix-radarr-periodic";
  containers.machine = {
    imports = [ module ];
    environment.systemPackages = [ pkgs.jq ];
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
    import json
    import shlex

    machine.wait_for_unit("multi-user.target")
    machine.wait_for_unit("apinix-radarr.timer")
    url = "http://127.0.0.1:7878/api/v3/config/ui"
    curl = "curl -fsS -H 'X-Api-Key: ${key}'"
    read_ui = f"{curl} {url}"
    initial = json.loads(machine.succeed(read_ui))
    assert initial["enableColorImpairedMode"]

    def change_ui():
        current = json.loads(machine.succeed(read_ui))
        current["enableColorImpairedMode"] = False
        current["showRelativeDates"] = not initial["showRelativeDates"]
        body = shlex.quote(json.dumps(current))
        machine.succeed(f"{curl} -X PUT --json {body} {url}/{current['id']}")

    def wait_for_correction():
        machine.wait_until_succeeds(f"{read_ui} | jq -e .enableColorImpairedMode", timeout=30)
        actual = json.loads(machine.succeed(read_ui))
        assert actual["showRelativeDates"] != initial["showRelativeDates"]

    with subtest("correct drift and preserve unmanaged settings"):
        change_ui()
        wait_for_correction()

    with subtest("retry after a missing credential"):
        machine.succeed("mv /run/key /run/saved-key")
        machine.wait_until_succeeds("systemctl is-failed --quiet apinix-radarr", timeout=30)
        change_ui()
        assert not json.loads(machine.succeed(read_ui))["enableColorImpairedMode"]
        machine.succeed("mv /run/saved-key /run/key")
        wait_for_correction()
  '';
}
