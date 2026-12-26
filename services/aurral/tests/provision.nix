{
  pkgs,
  module,
  servicePkgs,
}:
pkgs.testers.runNixOSTest {
  name = "apinix-aurral-provision";
  containers.machine = {
    imports = [
      module
      (import ../../../nix/checks/service.nix ./provision.py)
    ];
    systemd = {
      tmpfiles.rules = [
        "C /run/password 0600 root root - /etc/machine-id"
        "d /srv/music 0755 aurral aurral -"
      ];
      services.aurral.serviceConfig.StateDirectoryMode = "0750";
      # Check before the main service has a chance to restore its own mode.
      services.apinix-aurral-setup.preStart = ''
        test "$(stat -c %a /var/lib/aurral)" = 750
        test "$(stat -c %a /var/lib/apinix-aurral-setup)" = 700
      '';
    };
    services.aurral = {
      enable = true;
      plugins = [ servicePkgs.aurralPlugins.lidarr ];
      directories = [ "/srv/music" ];
      environment.LIBRARY_FOLDER = "/var/lib/aurral-music";
    };
    services.aurral.apinix = {
      enable = true;
      provision.administrator = "owner";
      resources = {
        users = {
          owner = {
            role = "admin";
            passwordFile = "/run/password";
          };
          listener = {
            role = "user";
            status = "disabled";
            passwordFile = "/run/password";
            permissions.addAlbum = false;
          };
        };
        libraryFolders."/srv/music" = { };
        plugins.lidarr = {
          priority = 12;
          capabilities.downloadSource = false;
          settings = {
            url = "http://127.0.0.1:8686";
            apiKeyFile = "/run/password";
          };
        };
      };
    };
  };
  testScript = ''
    machine.wait_for_unit("multi-user.target")
    machine.succeed("systemctl start apinix-aurral")
    assert "No changes" in machine.succeed("apinix-aurral-preview")
    machine.succeed("python /etc/apinix-test/test.py")
  '';
}
