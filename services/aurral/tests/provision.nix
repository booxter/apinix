{
  pkgs,
  module,
  servicePkgs,
  resources,
}:
let
  plugins = resources ? plugins;
in
pkgs.testers.runNixOSTest {
  name = "apinix-aurral-provision";
  containers.machine = {
    imports = [ module ];
    environment.systemPackages = [ pkgs.jq ];
    systemd.tmpfiles.rules = [
      "C /run/password 0600 root root - /etc/machine-id"
      "d /srv/music 0755 aurral aurral -"
    ];
    services.aurral = {
      enable = true;
      plugins = pkgs.lib.optional plugins servicePkgs.aurralPlugins.lidarr;
      directories = [ "/srv/music" ];
      environment.LIBRARY_FOLDER = "/var/lib/aurral-music";
    };
    apinix.aurral = {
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
      }
      // pkgs.lib.optionalAttrs (resources ? libraryFolders) {
        libraryFolders."/srv/music" = { };
      }
      // pkgs.lib.optionalAttrs plugins {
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
    start_all()
    machine.wait_for_unit("multi-user.target")
    machine.succeed("systemctl start apinix-aurral")
    assert "No changes" in machine.succeed("apinix-aurral-preview")
    key = "/var/lib/apinix-aurral-setup/api-key"
    machine.succeed(
        f"test $(stat -c %a {key}) = 600",
        f"umask 077; sed 's/^/X-Api-Key: /' {key} > /run/header",
    )
    api = "http://127.0.0.1:3001/api"
    curl = "curl -fsS -H @/run/header"
    machine.succeed(
        f"{curl} {api}/users | jq -e " +
        """'length == 2 and any(.[]; .username == "listener" and .status == "disabled" and .permissions.addAlbum == false)'""",
        ${pkgs.lib.optionalString plugins ''
          f"{curl} {api}/plugins | jq -e --rawfile key /run/password " +
          """'.plugins[] | select(.id == "lidarr") | .priority == 12 and .settings.apiKey == ($key|rtrimstr("\\n"))'""",
        ''}
        "systemctl restart aurral",
        "systemctl start apinix-aurral",
    )
    assert "No changes" in machine.succeed("apinix-aurral-preview")
  '';
}
