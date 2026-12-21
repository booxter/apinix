{
  pkgs,
  module,
  implementation,
  sections,
}:
let
  express = implementation == "express";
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
      settings = {
        server = {
          dateTimeFormat = "day-first";
          integrations = {
            ytdlp.priority = 42;
            slskd.apiKeyFile = "/run/connection";
          }
          // lib.optionalAttrs (!express) {
            prowlarr.indexers."1".priority = 27;
          };
        }
        // lib.optionalAttrs (!express) {
          qualityProfile.intervalDays = 6;
          inbox.news = false;
        };
      }
      // lib.optionalAttrs (!express) {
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
    ${
      if express then
        ''
          # The Express wizard requires a Lidarr connection and issues the
          # server key through an authenticated session.
          owner["lidarr"] = {
              "url": "http://127.0.0.1:8686", "apiKey": "test",
              "qualityProfileId": 1, "metadataProfileId": 1,
          }
          post("onboarding/complete", owner)
          login = shlex.quote(json.dumps({"username": "owner", "password": "test-password"}))
          machine.succeed(
              f"umask 077; curl -fsS --json {login} {api}/auth/login | "
              """jq -er '"Authorization: Bearer " + .token' > /run/session""",
              f"curl -fsS -H @/run/session {api}/auth/api-key | jq -er .apiKey > /run/key",
              "sed 's/^/X-Api-Key: /' /run/key > /run/header",
          )
        ''
      else
        ''
          post("onboarding/complete", owner)
        ''
    }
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
        r"""'.inbox.shows == false ${pkgs.lib.optionalString (!express) "and .inbox.news == false"}
        and .integrations.prowlarr.indexers["2"].priority == 31
        and .integrations.slskd.apiKey == ($key|rtrimstr("\n"))'"""
    )
  '';
}
