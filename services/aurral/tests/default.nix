{ pkgs, module }:
pkgs.testers.runNixOSTest {
  name = "apinix-aurral";
  containers.machine = { lib, ... }: {
    imports = [
      module
      (import ../../../nix/checks/service.nix ./test.py)
    ];
    services.aurral = {
      enable = true;
      environment.LIBRARY_FOLDER = "/var/lib/aurral-music";
      environmentFile = "/run/aurral.env";
    };
    systemd.services.apinix-aurral.wantedBy = lib.mkForce [ ];
    systemd.services.aurral.wantedBy = lib.mkForce [ ];
    services.aurral.apinix = {
      enable = true;
      apiKeyFile = "/run/key";
      settings = {
        server = {
          dateTimeFormat = "day-first";
          qualityProfile.intervalDays = 6;
          inbox.news = false;
          integrations = {
            prowlarr.indexers."1".priority = 27;
            ytdlp.priority = 42;
            slskd.apiKeyFile = "/run/connection";
          };
        };
        playlistWorker.concurrency = 2;
      };
    };
  };
  testScript = ''
    machine.wait_for_unit("multi-user.target")
    machine.succeed(
        "umask 077; cat /proc/sys/kernel/random/uuid > /run/key",
        "cat /proc/sys/kernel/random/uuid > /run/connection",
        "sed 's/^/AURRAL_API_KEY=/' /run/key > /run/aurral.env",
        "systemctl start aurral",
    )
    machine.wait_until_succeeds("curl -fsS http://127.0.0.1:3001/api/health/bootstrap")
    machine.succeed("python /etc/apinix-test/test.py")
  '';
}
