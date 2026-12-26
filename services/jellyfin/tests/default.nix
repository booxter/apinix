{
  pkgs,
  module,
  schemaFile,
}:
let
  schema = builtins.fromJSON (builtins.readFile schemaFile);
  values = import ../../../lib/tests/values.nix;

  # Use fields that can change without restarting the server or losing access.
  writable = {
    system = "ServerName";
    database = "LockingBehavior";
    branding = "LoginDisclaimer";
    network = "EnableUPnP";
    encoding = "EnableHardwareEncoding";
    metadata = "UseFileCreationTimeForDateAdded";
    livetv = "SaveRecordingNFO";
    subtitles = "RequirePerfectMatch";
    xbmcmetadata = "SaveImagePathsInNfo";
  };
  fixture =
    name: section:
    let
      field = writable.${name};
      samples = values section.settings.properties.${field};
    in
    {
      inherit (section) path;
      writePath = section.write.path;
      managed.${field} = builtins.head samples;
      drift.${field} = builtins.elemAt samples 1;
    };
  sections = builtins.mapAttrs fixture schema.sections;
in
pkgs.testers.runNixOSTest {
  name = "apinix-jellyfin";
  containers.machine = {
    imports = [
      module
      ../docs/examples/plugin-task.nix
      ./repository.nix
    ];
    services.jellyfin.enable = true;
    systemd.tmpfiles.rules = [ "d /srv/movies 0755 jellyfin jellyfin -" ];
    services.jellyfin.apinix = {
      enable = true;
      apiKeyFile = "/run/jellyfin-key";
      resources = {
        plugins.a629c0dafac54c7e931a7174223f14c8.configurationFile = "/run/audiodb.json";
        apiKeys.Example = { };
        devices.test.CustomName = "Test machine";
        scheduledTasks.DeleteCacheFiles.triggers = [
          {
            Type = "DailyTrigger";
            TimeOfDayTicks = 108000000000;
          }
        ];
        users.alice = {
          displayPreferences.Apinix.usersettings.ShowSidebar = true;
          passwordFile = "/run/alice";
          policy = {
            EnableAllFolders = false;
            enabledFolderNames = [ "Movies" ];
          };
          configuration = {
            orderedViewNames = [ "Movies" ];
            AudioLanguagePreference = "eng";
          };
        };
        libraries.Movies = {
          collectionType = "movies";
          libraryOptions = {
            PathInfos = [ { Path = "/srv/movies"; } ];
            EnableRealtimeMonitor = false;
            TypeOptions = [
              {
                Type = "Movie";
                MetadataFetchers = [ "TheMovieDb" ];
              }
            ];
          };
        };
      };
      settings = (builtins.mapAttrs (_: section: section.managed) sections) // {
        livetv = sections.livetv.managed // {
          ListingProviders = [
            {
              Id = "test";
              Type = "xmltv";
              Path = "/srv/guide.xml";
              PasswordFile = "/run/guide-secret";
              ChannelMappings = [
                {
                  Name = "tuner";
                  Value = "provider";
                }
              ];
            }
          ];
        };
        network = sections.network.managed // {
          CertificatePasswordFile = "/run/certificate-secret";
        };
        system = sections.system.managed // {
          TrickplayOptions.ProcessThreads = 4;
        };
      };
    };
    # The test creates the first API key after completing the setup wizard.
    systemd.services.apinix-jellyfin.wantedBy = pkgs.lib.mkForce [ ];
    environment = {
      systemPackages = [ pkgs.python3 ];
      etc = {
        "sections.json".text = builtins.toJSON sections;
        "test.py".source = ./test.py;
      };
    };
  };
  testScript = ''
    machine.wait_until_succeeds("curl -fsS http://127.0.0.1:9001/manifest.json")
    machine.wait_until_succeeds("curl -fsS http://127.0.0.1:8096/Startup/FirstUser")
    machine.succeed("python /etc/test.py")
  '';
}
