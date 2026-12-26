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
    imports = [
      module
      (import ../../../nix/checks/service.nix ./test.py)
    ];
    environment = {
      systemPackages = [ apinixRuntimes.audiobookshelf ];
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
    machine.wait_for_unit("multi-user.target")
    machine.wait_for_open_port(8000)
    machine.succeed("python /etc/apinix-test/test.py ${release.packageVersion}")
  '';
}
