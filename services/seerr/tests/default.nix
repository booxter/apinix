{
  pkgs,
  module,
  release,
}:
let
  schema = builtins.fromJSON (builtins.readFile (release.schemaFile release.defaultApi));
  libraries = pkgs.lib.mapAttrsToList (name: resource: {
    inherit name;
    inherit (resource) path;
  }) (pkgs.lib.filterAttrs (name: _: pkgs.lib.hasSuffix "Libraries" name) schema.resources);
  agents = pkgs.lib.filterAttrs (name: _: pkgs.lib.hasPrefix "notifications" name) schema.sections;
  # Seerr checks both remote endpoints before it persists a connection.
  endpoints = pkgs.linkFarm "media-endpoints" {
    "api/v3/tag" = pkgs.writeText "tags.json" (
      builtins.toJSON [
        {
          id = 3;
          label = "requested";
        }
        {
          id = 7;
          label = "anime";
        }
      ]
    );
    "api/v3/qualityprofile" = pkgs.writeText "profiles.json" (
      builtins.toJSON [
        {
          id = 42;
          name = "Any";
        }
        {
          id = 67;
          name = "Anime";
        }
      ]
    );
    "index.html" = pkgs.writeText "plex.json" (
      builtins.toJSON {
        MediaContainer = {
          machineIdentifier = "server";
          friendlyName = "Plex";
        };
      }
    );
    "library/sections" = pkgs.writeText "libraries.json" (
      builtins.toJSON {
        MediaContainer.Directory = [
          {
            key = "1";
            title = "Films";
            type = "movie";
          }
        ];
      }
    );
    "api/v2" = pkgs.writeText "tautulli.json" (
      builtins.toJSON {
        response.data.tautulli_version = "2.9.0";
      }
    );
  };
  connection = {
    hostname = "127.0.0.1";
    apiKeyFile = "/run/connection";
    useSsl = false;
    port = 8000;
    activeProfileName = "Any";
    tags = [ "requested" ];
    activeDirectory = "/media";
    is4k = false;
    isDefault = true;
  };
in
pkgs.testers.runNixOSTest {
  name = "apinix-seerr";
  containers.machine = { apinixRuntimes, lib, ... }: {
    imports = [
      module
      (import ../../../nix/checks/service.nix ./test.py)
    ];
    environment.systemPackages = [ apinixRuntimes.seerr ];
    environment.etc."libraries.json".text = builtins.toJSON libraries;
    systemd = {
      tmpfiles.rules = [
        "C /run/admin 0600 root root - /etc/machine-id"
        "d /srv/movies 0755 jellyfin jellyfin -"
      ];
      # Check preview before applying the declaration.
      services.apinix-seerr.wantedBy = lib.mkForce [ ];
      services.media-endpoints = {
        wantedBy = [ "multi-user.target" ];
        serviceConfig = {
          DynamicUser = true;
          RuntimeDirectory = "media-endpoints";
          WorkingDirectory = endpoints;
          ExecStart = "${lib.getExe' pkgs.python3 "python"} ${./endpoints.py}";
        };
      };
    };
    services.jellyfin = {
      enable = true;

      apinix = {
        enable = true;
        provision.administrator = "owner";
        resources.libraries.Movies = {
          collectionType = "movies";
          libraryOptions.PathInfos = [ { Path = "/srv/movies"; } ];
        };
        resources.users.owner = {
          passwordFile = "/run/admin";
          policy.IsAdministrator = true;
        };
      };
    };

    services.seerr = {
      enable = true;
      stateRevision = 1;

      apinix = {
        enable = true;
        provision.jellyfin = {
          administrator = "owner";
          passwordFile = "/run/admin";
        };
        settings = lib.recursiveUpdate (builtins.mapAttrs (_: _: { embedPoster = false; }) agents) {
          main.applicationTitle = "Requests";
          main.defaultPermissions = [ "REQUEST" ];
          network.trustProxy = true;
          jellyfin.externalHostname = "https://media.example.org";
          plex = {
            ip = "127.0.0.1";
            port = 8000;
          };
          tautulli = {
            hostname = "127.0.0.1";
            port = 8000;
          };
          # A provider change requires external network access.
          metadata.tv = "tmdb";
          notificationsTelegram.options.botAPIFile = "/run/connection";
          notificationsTelegram.types = [
            "MEDIA_PENDING"
            "MEDIA_FAILED"
          ];
          notificationsNtfy.options = {
            url = "http://127.0.0.1:8000";
            topic = "requests";
            priority = "High";
          };
          notificationsGotify.options = {
            url = "http://127.0.0.1:8000";
            tokenFile = "/run/connection";
          };
        };
        resources = {
          radarr.movies = connection // {
            minimumAvailability = "released";
          };
          sonarr.shows = connection // {
            activeAnimeProfileName = "Anime";
            animeTags = [ "anime" ];
            enableSeasonFolders = true;
          };
          jobs.download-sync.schedule = "0 */7 * * * *";
          discoverSliders = [
            {
              type = "TRENDING";
              enabled = false;
            }
            {
              type = "TMDB_SEARCH";
              title = "Classics";
              data = "classics";
              enabled = true;
            }
          ];
          overrideRules.anime = {
            radarr = "movies";
            userEmails = [
              "alice@example.org"
              "bob@example.org"
            ];
            genre = "16";
            profileName = "Anime";
            rootFolder = "/anime";
          };
          blocklist.film = {
            mediaType = "movie";
            tmdbId = 12345;
            userEmail = "alice@example.org";
            title = "Example";
          };
          users."bob@example.org".passwordFile = "/run/admin";
          users."alice@example.org" = {
            passwordFile = "/run/admin";
            general = {
              username = "Alice";
              locale = "en";
              movieQuotaDays = 7;
              movieQuotaLimit = 5;
            };
            permissions = [
              "REQUEST"
              "REQUEST_4K"
            ];
            notifications.notificationTypes = {
              email = [
                "MEDIA_APPROVED"
                "MEDIA_AVAILABLE"
              ];
              telegram = [ "MEDIA_PENDING" ];
            };
          };
        };
      };
    };
  };
  testScript = ''
    machine.wait_for_unit("multi-user.target")
    machine.wait_until_succeeds("apinix-jellyfin-preview | grep 'No changes'")
    machine.wait_until_succeeds("curl -fsS http://127.0.0.1:5055/api/v1/status")
    machine.succeed("python /etc/apinix-test/test.py ${release.packageVersion}")
  '';
}
