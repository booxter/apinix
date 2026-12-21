{ pkgs, module }:
pkgs.testers.runNixOSTest {
  name = "apinix-audiobookshelf";
  containers.machine = {
    imports = [ module ];
    environment.systemPackages = [ pkgs.jq ];
    environment.etc."apprise.json".text = builtins.toJSON [ "json://127.0.0.1/notify" ];
    systemd.tmpfiles.rules = [
      "d /srv/books 0755 audiobookshelf audiobookshelf -"
      "d /srv/podcasts 0755 audiobookshelf audiobookshelf -"
      "C /run/password 0600 root root - /etc/machine-id"
    ];
    services.audiobookshelf.enable = true;
    apinix.audiobookshelf = {
      enable = true;
      apiKeyFile = "/run/key";
      settings = {
        backups.backupLocation = "/var/lib/audiobookshelf/snapshots";
        sorting.sortingPrefixes = [
          "a"
          "the"
          "le"
        ];
        server.backupsToKeep = 4;
        authentication = {
          authOpenIDButtonText = "My login";
          authOpenIDClientSecretFile = "/run/password";
        };
        email = {
          host = "mail.example.org";
          passFile = "/run/password";
          ereaderDevices = [
            {
              name = "Reader";
              email = "reader@example.org";
              availabilityOption = "adminOrUp";
              users = [ ];
            }
          ];
        };
        notifications.maxNotificationQueue = 25;
      };
      resources = {
        libraries.Books = {
          displayOrder = 5;
          folders = [ { fullPath = "/srv/books"; } ];
          settings.audiobooksOnly = true;
        };
        libraries.Podcasts = {
          folders = [ { fullPath = "/srv/podcasts"; } ];
          mediaType = "podcast";
          settings.disableWatcher = true;
        };
        podcasts."/srv/podcasts/Local" = {
          libraryName = "Podcasts";
          media = {
            metadata = {
              title = "Local";
              feedUrl = "http://127.0.0.1:9000/feed";
            };
            autoDownloadEpisodes = false;
            maxEpisodesToKeep = 7;
          };
        };
        metadataProviders.Local = {
          url = "http://127.0.0.1:9000";
          mediaType = "book";
        };
        notifications.backup = {
          eventName = "onBackupFailed";
          urlsFile = "/etc/apprise.json";
          titleTemplate = "Backup";
          bodyTemplate = "Failed";
          enabled = false;
          type = "failure";
        };
      };
    };
    systemd.services.apinix-audiobookshelf.unitConfig.ConditionPathExists = "/run/key";
  };
  testScript = ''
    start_all()
    machine.wait_for_unit("multi-user.target")
    machine.wait_for_open_port(8000)
    url = "http://127.0.0.1:8000"
    key = "/run/key"
    machine.succeed(
        f"""curl -fsS --json '{{"newRoot":{{"username":"owner","password":"example"}}}}' {url}/init""",
        f"""umask 077; curl -fsS --json '{{"username":"owner","password":"example"}}' {url}/login | jq -er .user.accessToken > {key}""",
    )
    apply = "systemctl start apinix-audiobookshelf"
    preview = "apinix-audiobookshelf-preview"
    pid = "systemctl show -p MainPID --value audiobookshelf"
    before = machine.succeed(pid)
    machine.succeed(apply)
    machine.wait_for_open_port(8000)
    assert before != machine.succeed(pid)
    after = machine.succeed(pid)
    assert "No changes" in machine.succeed(preview)
    machine.succeed(f"umask 077; sed 's/^/Authorization: Bearer /' {key} > /run/header")
    api = f"curl -fsS -H @/run/header {url}/api"
    folder_id = f"""{api}/libraries | jq -er '.libraries[] | select(.name == "Books") | .folders[0].id'"""
    original = machine.succeed(folder_id)
    rule = machine.succeed(f"{api}/notifications | jq -er '.settings.notifications[0].id'").strip()
    machine.succeed(
        f"""{api}/emails/settings -X PATCH --json '{{"host":"changed","port":2525}}'""",
        f"{api}/emails/settings | jq -e '.settings.pass != null'",
        f"{api}/notifications | jq -e '.settings.maxNotificationQueue == 25'",
        f"""{api}/notifications/{rule} -X PATCH --json '{{"id":"{rule}","titleTemplate":"changed"}}'""",
    )
    drift = machine.succeed(preview)
    assert "email.host" in drift and "notifications.backup" in drift
    machine.succeed(apply)
    machine.succeed(f"{api}/emails/settings | jq -e '.settings.port == 2525'")
    assert original == machine.succeed(folder_id)
    assert after == machine.succeed(pid)
    assert "No changes" in machine.succeed(preview)
  '';
}
