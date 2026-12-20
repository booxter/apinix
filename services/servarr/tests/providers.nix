{
  lib,
  name,
  schema,
  root,
}:
let
  # Disabled providers exercise normal validation without external services.
  url = "http://127.0.0.1:8383";
  credential = "/etc/machine-id";
  webhook = {
    implementation = "Webhook";
    fields.url = url;
    secretFiles.password = "/run/apinix-password";
  };
  fixtures = {
    notification = webhook;
    connection = webhook;
    downloadclient = {
      implementation = "UsenetBlackhole";
      enable = false;
      fields = {
        nzbFolder = "/tmp/nzb";
      }
      // lib.optionalAttrs (name != "prowlarr") {
        watchFolder = "/tmp/watch";
      };
    };
    indexer = {
      implementation = "Newznab";
      tagNames = [ "retained" ];
      downloadClient = "Apinix";
      fields.baseUrl = url;
      secretFiles.apiKey = credential;
    }
    // (
      if name == "prowlarr" then
        {
          enable = false;
          appProfileId = 1;
        }
      else
        {
          enableRss = false;
          enableAutomaticSearch = false;
          enableInteractiveSearch = false;
        }
    );
    applications = {
      implementation = "Radarr";
      syncLevel = "disabled";
      fields = {
        baseUrl = url;
        prowlarrUrl = "http://127.0.0.1:8787";
      };
      secretFiles.apiKey = credential;
    };
    importlist = {
      rootFolderPath = root;
      qualityProfile = "Apinix";
    }
    // (
      if name == "radarr" then
        {
          implementation = "StevenLuImport";
          enabled = false;
          fields.link = url;
        }
      else
        {
          implementation = "CustomImport";
          enableAutomaticAdd = false;
          fields.baseUrl = url;
        }
    )
    // lib.optionalAttrs (name == "lidarr") {
      metadataProfile = "Apinix";
    }
    // lib.optionalAttrs (name == "sonarr") {
      language = {
        id = 1;
        name = "English";
      };
    };
  };
in
lib.mapAttrs (resource: _: { Apinix = fixtures.${resource}; }) (
  lib.filterAttrs (_: spec: spec.kind or null == "provider") schema.resources
)
