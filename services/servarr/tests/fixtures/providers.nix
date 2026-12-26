{
  lib,
  name,
  application,
  schema,
  root,
  supported,
  ...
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
    metadata = {
      implementation = "XbmcMetadata";
      enable = true;
    };
    # An untagged proxy is disabled, so validation needs no external service.
    indexerproxy = {
      implementation = "Http";
      fields.host = "127.0.0.1";
      fields.port = 8383;
    };
    notification = webhook;
    connection = webhook;
    downloadclient = {
      implementation = "UsenetBlackhole";
      enable = false;
      fields = {
        nzbFolder = "/tmp/nzb";
      }
      // lib.optionalAttrs (application.watchFolder or true) {
        watchFolder = "/tmp/watch";
      };
    }
    // lib.optionalAttrs (name == "prowlarr") {
      categories = [
        {
          categories = [
            "Movies"
            "Movies/HD"
          ];
          clientCategory = "films";
        }
        {
          categories = [
            "Books/EBook"
            8000
          ];
          clientCategory = "reading";
        }
      ];
    };
    indexer = {
      implementation = "Newznab";
      fields.baseUrl = url;
      secretFiles.apiKey = credential;
    }
    // lib.optionalAttrs (application ? indexerTemplate) { templateName = application.indexerTemplate; }
    // supported "indexer" {
      tagNames = [ "retained" ];
      downloadClient = "Apinix";
      enable = false;
      appProfile = "Apinix";
      enableRss = false;
      enableAutomaticSearch = false;
      enableInteractiveSearch = false;
    };
    applications = {
      implementation = "Radarr";
      syncLevel = "disabled";
      fields = {
        baseUrl = url;
        prowlarrUrl = "http://127.0.0.1:8787";
      };
      secretFiles.apiKey = credential;
    };
    importlist =
      (
        if application ? importList then
          application.importList url
        else
          {
            implementation = "CustomImport";
            enableAutomaticAdd = false;
            fields.baseUrl = url;
          }
      )
      // supported "importlist" {
        rootFolderPath = root;
        qualityProfile = "Apinix";
        metadataProfile = "Apinix";
        language = "Ukrainian";
      };
  };
in
lib.mapAttrs (
  resource: _:
  let
    key = if resource == "metadata" then "Kodi (XBMC) / Emby" else "Apinix";
  in
  {
    ${key} = fixtures.${resource};
  }
) (lib.filterAttrs (_: spec: spec ? fieldLayout.secrets) schema.resources)
