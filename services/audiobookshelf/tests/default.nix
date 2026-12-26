{
  pkgs,
  module,
  release,
}:
let
  audio = pkgs.runCommand "track.mp3" { } ''
    ${pkgs.lib.getExe pkgs.ffmpeg-headless} -loglevel error -f lavfi -i sine=duration=5 -f mp3 "$out"
  '';
in
pkgs.testers.runNixOSTest {
  name = "apinix-audiobookshelf";
  containers.machine = { apinixRuntimes, ... }: {
    imports = [ module ];
    environment = {
      systemPackages = [
        pkgs.jq
        apinixRuntimes.audiobookshelf
      ];
      etc."apprise.json".text = builtins.toJSON [ "json://127.0.0.1/notify" ];
    };
    systemd.tmpfiles.rules = [
      "d /srv/books 0755 audiobookshelf audiobookshelf -"
      "d /srv/books/First 0755 audiobookshelf audiobookshelf -"
      "d /srv/books/Second 0755 audiobookshelf audiobookshelf -"
      "C /srv/books/First/first.mp3 0644 audiobookshelf audiobookshelf - ${audio}"
      "C /srv/books/Second/second.mp3 0644 audiobookshelf audiobookshelf - ${audio}"
      "d /srv/extra 0755 audiobookshelf audiobookshelf -"
      "d /srv/podcasts 0755 audiobookshelf audiobookshelf -"
      "C /run/password 0600 root root - /etc/machine-id"
    ];
    services.audiobookshelf.enable = true;
    services.audiobookshelf.apinix = {
      enable = true;
      apiKeyFile = "/run/key";
      resourceFiles.users = "/run/readers";
      settingsFiles.email = {
        user = "/run/smtp-user";
        ereaderDevices = {
          path = "/run/devices";
          format = "json";
        };
      };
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
    import json
    import shlex

    start_all()
    machine.wait_for_unit("multi-user.target")
    machine.wait_for_open_port(8000)
    url = "http://127.0.0.1:8000"
    key = "/run/key"
    def declare_reader(password: str) -> None:
        reader = {
            "password": password,
            "managePassword": True,
            "isActive": True,
            "permissions": {"accessAllLibraries": False},
            "libraryNames": ["Books"],
        }
        contents = shlex.quote(json.dumps({"private-reader": reader}))
        machine.succeed(f"umask 077; printf %s {contents} > /run/readers")

    declare_reader("initial-password")
    devices = [{"name": "Reader", "email": "reader@example.org", "availabilityOption": "adminOrUp", "users": []}]
    machine.succeed(
        "umask 077; echo books@example.org > /run/smtp-user",
        f"umask 077; printf %s {shlex.quote(json.dumps(devices))} > /run/devices",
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
    machine.succeed(
        f"""{api}/emails/settings | jq -e '.settings | .user == "books@example.org" and .ereaderDevices[0].email == "reader@example.org"'"""
    )
    declare_reader("rotated-password")
    assert machine.succeed(preview).strip() == "Would update users (private: 1)"
    machine.succeed(apply)
    assert machine.succeed(preview).strip() == "No changes"
    machine.succeed(
        f"""curl -fsS --json '{{"username":"private-reader","password":"rotated-password"}}' {url}/login | jq -e '.user.accessToken != null'"""
    )
    folder_id = f"""{api}/libraries | jq -er '.libraries[].folders[] | select(.fullPath == "/srv/books") | .id'"""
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

    # Media IDs come from the server after scanning the two local tracks.
    command = (
        f"apinix {{action}} audiobookshelf --url {url} --api-key-file {key} "
        "--strict --package-version ${release.packageVersion} --state-dir /run/standalone --config /run/media.json"
    )

    def reconcile(resources: dict) -> None:
        manifest = shlex.quote(json.dumps({"resources": resources}))
        machine.succeed(f"printf %s {manifest} > /run/media.json")
        expected = machine.succeed(command.format(action="preview"))
        assert "Would" in expected, expected
        assert expected == machine.succeed(command.format(action="preview"))
        machine.succeed(command.format(action="apply"))
        assert "No changes" in machine.succeed(command.format(action="preview"))

    conflict = {
        "resourceFiles": {"users": "/run/readers"},
        "resources": {"libraries": {"Books": {"absent": True}}},
    }
    machine.succeed(f"printf %s {shlex.quote(json.dumps(conflict))} > /run/media.json")
    error = machine.fail(command.format(action="apply") + " 2>&1")
    assert "reference to removed" in error and "private-reader" not in error

    library = machine.succeed(f"""{api}/libraries | jq -er '.libraries[] | select(.name == "Books") | .id'""").strip()
    machine.succeed(f"{api}/libraries/{library}/scan -X POST")
    items = f"{api}/libraries/{library}/items"
    machine.wait_until_succeeds(f"{items} | jq -e '.total == 2'")
    first, second = [item["id"] for item in json.loads(machine.succeed(items))["results"]]
    reconcile({
        "libraries": {"Books": {"folders": [{"fullPath": "/srv/extra"}]}},
        "collections": {"Stories": {"libraryName": "Books", "books": [first]}},
        "playlists": {"Drive": {"libraryName": "Books", "items": [{"libraryItemId": first}]}},
        "feeds": {"local": {"entityType": "libraryItem", "entityId": first, "serverAddress": url}},
        "shares": {first: {"slugFile": "/run/password", "expiresAt": 0, "isDownloadable": False}},
    })
    assert original == machine.succeed(folder_id)
    reconcile({
        "libraries": {"Books": {"removeFolders": ["/srv/extra"]}},
        "collections": {"Stories": {"books": [second, first]}},
        "playlists": {"Drive": {"items": [{"libraryItemId": second}]}},
        "shares": {first: {"isDownloadable": True, "replace": True}},
    })
    reconcile({
        "collections": {"Stories": {"absent": True}},
        "playlists": {"Drive": {"absent": True}},
        "feeds": {"local": {"absent": True}},
        "shares": {first: {"absent": True}},
    })
    machine.succeed(f"{items} | jq -e '.total == 2'")

    issue = {"userName": "owner", "issue": True, "isActive": True}
    reconcile({"apiKeys": {"first": issue}})
    reconcile({"apiKeys": {"first": {"absent": True}, "second": issue}})
    machine.succeed(
        "test $(stat -c %a /run/standalone/keys/second) = 600",
        f"""{api}/api-keys | jq -e '[.apiKeys[].name] == ["second"]'""",
    )
    reconcile({"metadataProviders": {"Local": {
        "url": "http://127.0.0.1:9100", "mediaType": "book", "replace": True,
    }}})
    reconcile({
        "metadataProviders": {"Local": {"absent": True}},
        "apiKeys": {"second": {"absent": True}},
        "podcasts": {"/srv/podcasts/Local": {"absent": True}},
    })
  '';
}
