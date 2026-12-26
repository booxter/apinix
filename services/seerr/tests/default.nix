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
    imports = [ module ];
    environment.systemPackages = [
      pkgs.jq
      apinixRuntimes.seerr
    ];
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
    import json
    import shlex

    machine.wait_for_unit("multi-user.target")
    machine.wait_until_succeeds("apinix-jellyfin-preview | grep 'No changes'")
    api = "http://127.0.0.1:5055/api/v1"
    machine.wait_until_succeeds(f"curl -fsS {api}/status")
    key = "/var/lib/apinix-seerr-setup/api-key"
    machine.succeed(
        f"curl -fsS {api}/settings/public | jq -e .initialized",
        "umask 077; cat /proc/sys/kernel/random/uuid > /run/connection",
        f"""umask 077; echo "X-Api-Key: $(cat {key})" > /run/header""",
    )

    def invocation():
        return machine.succeed("systemctl show -p InvocationID --value seerr")

    def apply():
        machine.succeed("systemctl start apinix-seerr || { journalctl -u apinix-seerr --no-pager; exit 1; }")

    before = invocation()
    preview = machine.succeed("apinix-seerr-preview")
    assert "network.trustProxy" in preview and "radarr.movies" in preview, preview
    assert before == invocation()
    apply()
    after = invocation()
    assert before != after
    machine.succeed(
        """jq -e '.radarr[0].activeProfileId == 42 and .sonarr[0].activeProfileId == 42 """
        """and .sonarr[0].activeAnimeProfileId == 67 """
        """and .radarr[0].tags == [3] and .sonarr[0].tags == [3] """
        """and .sonarr[0].animeTags == [7]' /var/lib/seerr/settings.json"""
    )
    machine.wait_until_succeeds("apinix-seerr-preview | grep 'No changes'")
    apply()
    assert after == invocation()

    def check_priority(agent, expected, change="."):
        url = f"{api}/settings/notifications/{agent}"
        received = "/run/media-endpoints/priority"
        machine.succeed(
            f"rm -f {received}",
            f"curl -fsS -H @/run/header {url} | jq '.types = 32 | {change}' "
            f"| curl -fsS -H @/run/header -H 'Content-Type: application/json' -d @- {url}/test",
            f"test $(cat {received}) = {expected}",
        )

    # Send the saved priority, then exercise each sender's missing-field fallback.
    check_priority("ntfy", 4)
    check_priority("ntfy", 3, "del(.options.priority)")
    check_priority("gotify", 0)
    check_priority("gotify", 7, ".options.priority = 7")
    check_priority("gotify", 1, "del(.options.priority)")

    def standalone(action):
        return machine.succeed(
            f"apinix {action} seerr --url {api} --api-key-file {key} "
            "--strict --package-version ${release.packageVersion} --state-dir /run/standalone --config /run/standalone.json"
        )

    def reconcile(declaration, expected="Updated"):
        config = shlex.quote(json.dumps(declaration))
        machine.succeed(f"echo {config} > /run/standalone.json")
        assert expected in standalone("apply")
        assert "No changes" in standalone("apply")

    # Numeric types must match the same built-in and custom sliders in order.
    reconcile({"resources": {"discoverSliders": [
        {"type": 4, "enabled": False},
        {"type": 17, "title": "Classics", "data": "classics", "enabled": True},
    ]}}, "No changes")

    curl = "curl -fsS -H @/run/header"
    alice = machine.succeed(
        f"{curl} {api}/user | jq -er " +
        """'.results[] | select(.email == "alice@example.org") | .id'"""
    ).strip()
    preferences = f"{api}/user/{alice}/settings"

    def account(**fields):
        reconcile({"resources": {"users": {"alice@example.org": fields}}})

    machine.succeed(
        f"{curl} {api}/settings/main | jq -e '.defaultPermissions == 32'",
        f"{curl} {preferences}/permissions | jq -e '.permissions == 1056'",
    )
    account(permissions=[])
    account(general={"movieQuotaLimit": 3})
    machine.succeed(f"{curl} {preferences}/permissions | jq -e '.permissions == 0'")

    telegram = f"{api}/settings/notifications/telegram"
    machine.succeed(
        f"{curl} {telegram} | jq -e '.types == 18'",
        f"{curl} {preferences}/notifications | jq -e '.notificationTypes.email == 12'",
    )
    account(notifications={"notificationTypes": {"email": []}})
    machine.succeed(
        f"{curl} {preferences}/notifications | jq -e "
        "'.notificationTypes | .email == 0 and .telegram == 2'",
        f"{curl} {telegram} | jq -e '.types == 18'",
    )
    reconcile({"settings": {"notificationsTelegram": {"types": []}}})
    machine.succeed(f"{curl} {telegram} | jq -e '.types == 0'")
    apply()
    machine.succeed("apinix-seerr-preview | grep 'No changes'")

    # Library IDs are assigned at run time. Use the same schema and CLI as the unit.
    for library in ${builtins.toJSON libraries}:
        machine.succeed(
            f"curl -fsS -X POST -H @/run/header {api}{library['path']}/sync "
            f"| jq -e --arg name {library['name']} "
            """'select(length == 1) | {resources:{($name):{(.[0].id):{enabled:true}}}}' > /run/standalone.json"""
        )
        assert "Updated" in standalone("apply")
        assert "No changes" in standalone("preview")

    # Change a managed action and an unmanaged one on the same rule.
    rule = machine.succeed(f"{curl} {api}/overrideRule | jq -er 'select(length==1) | .[0].id'").strip()
    def override(**actions):
        entry = {"radarr": "movies", "genre": "16", **actions}
        reconcile({"resources": {"overrideRules": {"anime": entry}}})

    override(profileName="Any", tags=["requested", 7])
    machine.succeed(
        f"{curl} {api}/overrideRule | jq -e --argjson id {rule} " +
        """'length == 1 and .[0].id == $id and .[0].profileId == 42 """
        """and .[0].tags == "3,7" and .[0].rootFolder == "/anime"'"""
    )
    override(tags=[])
    machine.succeed(
        f"{curl} {api}/overrideRule | jq -e --argjson id {rule} " +
        """'length == 1 and .[0].id == $id and .[0].profileId == 42 """
        """and .[0].tags == null and .[0].rootFolder == "/anime"'""",
        f"{curl} {api}/settings/radarr | jq -e '.[0].tags == [3]'",
    )
    machine.succeed(
        f"{curl} {api}/overrideRule | jq " +
        """'.[0] | .rootFolder = "/changed" | .tags = "7"' """ +
        f"| {curl} -X PUT -H 'Content-Type: application/json' -d @- {api}/overrideRule/{rule} >/dev/null",
        f"{curl} {api}/settings/discover | jq -e " +
        """'length > 2 and .[0].type == 4 and .[0].enabled == false and .[1].title == "Classics"'""",
    )
    assert "overrideRules.anime" in machine.succeed("apinix-seerr-preview")
    apply()
    machine.succeed(
        f"{curl} {api}/overrideRule | jq -e --argjson id {rule} " +
        """'length == 1 and .[0].id == $id and .[0].profileId == 67 and .[0].rootFolder == "/anime" and .[0].tags == "7"'""",
        f"{curl} {api}/settings/radarr | jq -e '.[0].activeProfileId == 42'",
    )

    # Rotate the secret, forcing replacement of existing connections by ID.
    machine.succeed("cat /proc/sys/kernel/random/uuid > /run/connection")
    changes = machine.succeed("apinix-seerr-preview")
    assert "radarr.movies" in changes and "sonarr.shows" in changes, changes
    apply()
    machine.succeed("apinix-seerr-preview | grep 'No changes'")
    assert after == invocation()
    machine.succeed(
        "jq -e --rawfile key /run/connection "
        """'(.radarr | length) == 1 and (.sonarr | length) == 1 and .radarr[0].apiKey == ($key|rtrimstr("\\n"))' """
        "/var/lib/seerr/settings.json"
    )
  '';
}
