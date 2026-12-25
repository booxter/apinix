{ pkgs, module }:
pkgs.testers.runNixOSTest {
  name = "apinix-audiobookshelf-provision";
  containers.machine = {
    imports = [ module ];
    environment.systemPackages = [ pkgs.jq ];
    systemd.tmpfiles.rules = [
      "C /run/password 0600 root root - /etc/machine-id"
      "d /srv/audio 0755 audiobookshelf audiobookshelf -"
    ];
    services.audiobookshelf.enable = true;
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
    start_all()
    machine.wait_for_unit("multi-user.target")
    key = "/var/lib/apinix-audiobookshelf-setup/api-key"
    machine.succeed(
        f"test $(stat -c %a {key}) = 600",
        f"umask 077; sed 's/^/Authorization: Bearer /' {key} > /run/header",
        "systemctl start apinix-audiobookshelf",
    )
    api = "curl -fsS -H @/run/header http://127.0.0.1:8000/api"
    machine.succeed(
        f"{api}/users | jq -e " +
        """'any(.users[]; .username == "listener" and (.permissions.accessAllLibraries | not) and (.librariesAccessible | length) == 1)'""",
        f"{api}/api-keys | jq -e '.apiKeys | length == 2'",
        "test $(stat -c %a /var/lib/apinix-audiobookshelf/keys/reader) = 600",
    )
    assert "No changes" in machine.succeed("apinix-audiobookshelf-preview")
  '';
}
