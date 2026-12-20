{
  pkgs,
  module,
  release,
}:
let
  schema = builtins.fromJSON (builtins.readFile (release.schemaFile release.default));
  agents = pkgs.lib.filterAttrs (name: _: pkgs.lib.hasPrefix "notifications" name) schema.sections;
  # Seerr checks both remote endpoints before it persists a connection.
  endpoints = pkgs.linkFarm "media-endpoints" {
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
    activeProfileId = 1;
    activeProfileName = "Any";
    activeDirectory = "/media";
    is4k = false;
    isDefault = true;
  };
in
pkgs.testers.runNixOSTest {
  name = "apinix-seerr";
  containers.machine = { lib, ... }: {
    imports = [ module ];
    environment.systemPackages = [
      pkgs.jq
      (pkgs.callPackage ../../../python { }).runtime
    ];
    environment.etc."seerr-schema.json".source = release.schemaFile release.default;
    systemd = {
      tmpfiles.rules = [
        "C /run/admin 0600 root root - /etc/machine-id"
        "d /srv/movies 0755 jellyfin jellyfin -"
      ];
      # The owner must sign in once before API key authentication works.
      services.apinix-seerr.wantedBy = lib.mkForce [ ];
      services.media-endpoints = {
        wantedBy = [ "multi-user.target" ];
        serviceConfig = {
          DynamicUser = true;
          ExecStart = "${pkgs.python3}/bin/python -m http.server 8000 --bind 127.0.0.1 --directory ${endpoints}";
        };
      };
    };
    services.jellyfin.enable = true;
    apinix.jellyfin = {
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

    services.seerr = {
      enable = true;
      stateRevision = 1;
    };
    apinix.seerr = {
      enable = true;
      apiKeyFile = "/run/seerr-key";
      settings = lib.recursiveUpdate (builtins.mapAttrs (_: _: { embedPoster = false; }) agents) {
        main.applicationTitle = "Requests";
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
      };
      resources = {
        radarr.movies = connection // {
          port = 7878;
          minimumAvailability = "released";
        };
        sonarr.shows = connection // {
          port = 8989;
          enableSeasonFolders = true;
        };
        jobs.download-sync.schedule = "0 */7 * * * *";
        discoverSliders = [
          {
            type = 4;
            enabled = false;
          }
          {
            type = 17;
            title = "Classics";
            data = "classics";
            enabled = true;
          }
        ];
        overrideRules.anime = {
          radarr = "movies";
          genre = "16";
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
          permissions = 32;
          notifications.notificationTypes.email = 2;
        };
      };
    };
  };
  testScript = ''
    machine.wait_for_unit("multi-user.target")
    machine.wait_until_succeeds("apinix-jellyfin-preview | grep 'No changes'")
    api = "http://127.0.0.1:5055/api/v1"
    machine.wait_until_succeeds(f"curl -fsS {api}/status")
    machine.succeed(
        "jq -n --rawfile password /run/admin "
        """'{username:"owner",password:($password|rtrimstr("\\n")),hostname:"127.0.0.1",port:8096,useSsl:false,urlBase:"",serverType:2,email:"owner@example.org"}' """
        f"| curl --fail-with-body -sS -H 'Content-Type: application/json' -d @- {api}/auth/jellyfin >/dev/null"
    )
    machine.succeed(
        "umask 077; jq -er .main.apiKey /var/lib/seerr/settings.json > /run/seerr-key",
        "umask 077; cat /proc/sys/kernel/random/uuid > /run/connection",
        """umask 077; echo "X-Api-Key: $(cat /run/seerr-key)" > /run/header""",
        f"curl -fsS -H @/run/header -X POST {api}/settings/initialize >/dev/null",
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
    machine.wait_until_succeeds("apinix-seerr-preview | grep 'No changes'")
    apply()
    assert after == invocation()

    # Library IDs are assigned at run time. Use the same schema and CLI as the unit.
    for server in ("jellyfin", "plex"):
        machine.succeed(
            f"curl -fsS -X POST -H @/run/header {api}/settings/{server}/library/sync "
            f"| jq -e --arg name {server}Libraries "
            """'select(length == 1) | {resources:{($name):{(.[0].id):{enabled:true}}}}' > /run/library.json"""
        )
        command = (
            f"apinix seerr --url {api} --api-key-file /run/seerr-key "
            "--schema /etc/seerr-schema.json --manifest /run/library.json"
        )
        assert "Updated" in machine.succeed(command)
        assert "No changes" in machine.succeed(command + " --preview")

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
