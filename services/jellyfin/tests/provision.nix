{ pkgs, module }:
pkgs.testers.runNixOSTest {
  name = "apinix-jellyfin-provision";
  containers.machine = {
    imports = [ module ];
    services.jellyfin.enable = true;
    systemd.tmpfiles.rules = [ "C /run/admin 0600 root root - /etc/machine-id" ];
    services.jellyfin.apinix = {
      enable = true;
      provision.administrator = "owner";
      resources.users.owner = {
        passwordFile = "/run/admin";
        policy.IsAdministrator = true;
      };
      settings.system.ServerName = "Home";
    };
  };
  testScript = ''
    machine.wait_for_unit("multi-user.target")
    machine.succeed(
        "systemctl status jellyfin",
        "systemctl show -P Result apinix-jellyfin.service | grep -Fx success",
    )
    machine.wait_until_succeeds("apinix-jellyfin-preview | grep 'No changes'")
    machine.succeed("systemctl restart jellyfin")
    machine.wait_until_succeeds("apinix-jellyfin-preview | grep 'No changes'")
  '';
}
