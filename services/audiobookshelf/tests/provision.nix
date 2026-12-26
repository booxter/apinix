{ pkgs, module }:
pkgs.testers.runNixOSTest {
  name = "apinix-audiobookshelf-provision";
  containers.machine = {
    imports = [
      module
      (import ../../../nix/checks/service.nix ./provision.py)
    ];
    systemd.tmpfiles.rules = [
      "C /run/password 0600 root root - /etc/machine-id"
      "d /srv/audio 0755 audiobookshelf audiobookshelf -"
      "d /srv/bookshelf 0750 audiobookshelf audiobookshelf -"
    ];
    services.audiobookshelf = {
      enable = true;
      dataDir = "/srv/bookshelf";
    };
    systemd.services.audiobookshelf.serviceConfig = {
      StateDirectory = pkgs.lib.mkForce null;
      WorkingDirectory = pkgs.lib.mkForce "/srv/bookshelf";
    };
    services.audiobookshelf.apinix = {
      enable = true;
      provision.administrator = "owner";
      settings.email.ereaderDevices = [
        {
          name = "Reader";
          email = "reader@example.org";
          availabilityOption = "specificUsers";
          userNames = [ "listener" ];
        }
      ];
      resources = {
        apiKeys.Apinix.isActive = true;
        apiKeys.reader = {
          issue = true;
          userName = "listener";
          isActive = true;
        };
        libraries.Audio.folders = [ { fullPath = "/srv/audio"; } ];
        users = {
          owner.passwordFile = "/run/password";
          listener = {
            managePassword = true;
            unlinkOpenID = true;
            passwordFile = "/run/password";
            isActive = true;
            libraryNames = [ "Audio" ];
            permissions.accessAllLibraries = false;
          };
        };
      };
    };
  };
  testScript = ''
    machine.wait_for_unit("multi-user.target")
    machine.succeed("systemctl start apinix-audiobookshelf")
    assert machine.succeed("stat -c %a /srv/bookshelf").strip() == "750"
    assert machine.succeed("stat -c %a /var/lib/apinix-audiobookshelf-setup").strip() == "700"
    machine.succeed("python /etc/apinix-test/test.py")
  '';
}
