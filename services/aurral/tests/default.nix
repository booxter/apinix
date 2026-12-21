{
  pkgs,
  module,
  implementation,
  sections,
}:
let
  fixture = import (./. + "/${implementation}.nix");
in
pkgs.testers.runNixOSTest {
  name = "apinix-aurral";
  containers.machine = { lib, ... }: {
    imports = [ module ];
    environment.systemPackages = [ pkgs.jq ];
    services.aurral = {
      enable = true;
      environment.LIBRARY_FOLDER = "/var/lib/aurral-music";
      environmentFile = "/run/aurral.env";
    };
    systemd.services.apinix-aurral.wantedBy = lib.mkForce [ ];
    systemd.services.aurral.wantedBy = lib.mkForce [ ];
    apinix.aurral = {
      enable = true;
      apiKeyFile = "/run/key";
      settings =
        lib.recursiveUpdate {
          server = {
            dateTimeFormat = "day-first";
            integrations = {
              ytdlp.priority = 42;
              slskd.apiKeyFile = "/run/connection";
            };
          };
        } fixture.settings
        // lib.optionalAttrs (sections ? playlistWorker) {
          playlistWorker.concurrency = 2;
        };
    };
  };
  testScript = ''
    import json
    import shlex

    start_all()
    machine.wait_for_unit("multi-user.target")
    machine.succeed(
        "umask 077; cat /proc/sys/kernel/random/uuid > /run/key",
        "cat /proc/sys/kernel/random/uuid > /run/connection",
        "sed 's/^/AURRAL_API_KEY=/' /run/key > /run/aurral.env",
        "sed 's/^/X-Api-Key: /' /run/key > /run/header",
        "systemctl start aurral",
    )
    api = "http://127.0.0.1:3001/api"
    machine.wait_until_succeeds(f"curl -fsS {api}/health/bootstrap")
    curl = "curl -fsS -H @/run/header"

    def post(path, data):
        body = shlex.quote(json.dumps(data))
        machine.succeed(f"{curl} --json {body} {api}/{path} >/dev/null")

    def apply():
        machine.succeed("systemctl start apinix-aurral")
        assert "No changes" in machine.succeed("apinix-aurral-preview")

    owner = {"authUser": "owner", "authPassword": "test-password"}
    ${fixture.onboard}
    post("settings", {
        "inbox": {"shows": False},
        "integrations": {"prowlarr": {"indexers": {"2": {"priority": 31}}}},
    })
    assert "server." in machine.succeed("apinix-aurral-preview")
    apply()
    post("settings", {"dateTimeFormat": "browser"})
    machine.succeed("cat /proc/sys/kernel/random/uuid > /run/connection")
    preview = machine.succeed("apinix-aurral-preview")
    assert "server.dateTimeFormat" in preview and "server.integrations" in preview
    apply()
    machine.succeed(
        f"{curl} {api}/settings | jq -e --rawfile key /run/connection " +
        r"""'.inbox.shows == false ${fixture.verify or ""}
        and .integrations.prowlarr.indexers["2"].priority == 31
        and .integrations.slskd.apiKey == ($key|rtrimstr("\n"))'"""
    )
  '';
}
