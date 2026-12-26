{
  schema,
  lib,
  root,
  supported,
  application,
  ...
}:
let
  quality = application.quality or "Bluray-720p";
  choice = name: [
    {
      inherit name;
      allowed = true;
    }
  ];
  delay =
    tag: order:
    {
      inherit order;
      tagNames = [ tag ];
      minimumCustomFormatScore = 17;
    }
    // supported "delayprofile" {
      enableUsenet = true;
      enableTorrent = true;
      preferredProtocol = "usenet";
      torrentDelay = 8;
      name = "Apinix ${tag}";
      items = lib.imap0 (
        index: protocol:
        protocol
        // {
          allowed = true;
          delay = index * 8;
        }
      ) schema.resources.delayprofile.examples.items;
    };
  # The template starts with the placeholder for unknown quality.
  cutoff = lib.last schema.resources.qualityprofile.choices.items;
in
builtins.intersectAttrs schema.resources {
  customfilter.history = {
    type = "history";
    label = "Apinix";
    filters = [
      {
        key = "sourceTitle";
        type = "contains";
        value = "Apinix";
      }
    ];
  };
  customfilter.indexers = {
    type = "indexers";
    label = "Apinix";
    filters = [
      {
        key = "name";
        type = "contains";
        value = "Local";
      }
    ];
  };
  appprofile.Apinix = {
    enableRss = true;
    enableAutomaticSearch = true;
    enableInteractiveSearch = true;
    minimumSeeders = 3;
  };
  autotagging.Apinix = {
    tagNames = [ "retained" ];
    specifications = {
      Monitored.implementation = "MonitoredSpecification";
      Quality = {
        implementation = "QualityProfileSpecification";
        fields.value = "Apinix";
      };
      Source = {
        implementation = "TagSpecification";
        fields.value = "source";
      };
    }
    // lib.optionalAttrs (schema.resources ? metadataprofile) {
      Metadata = {
        implementation = "MetadataProfileSpecification";
        fields.value = "Apinix";
      };
    };
  };
  languageprofile.Deprecated.upgradeAllowed = true;
  releaseprofile.Apinix = {
    enabled = true;
    required = [ "Apinix" ];
    ignored = [ "Sample" ];
    tagNames = [ "retained" ];
  }
  // supported "releaseprofile" {
    indexer = "Apinix";
    indexerNames = [ "Apinix" ];
    airDateGracePeriod = 1;
  };
  remotepathmapping.downloads = {
    host = "downloader";
    remotePath = "/downloads/";
    localPath = "${root}/";
  };
  importlistexclusion.Apinix = supported "importlistexclusion" {
    tvdbId = 12345;
    title = "Apinix";
    foreignId = "f653b1fb-2f5e-4c73-b142-8631489739fa";
    artistName = "Apinix";
  };
  exclusions.Apinix = {
    tmdbId = 12345;
    movieTitle = "Apinix";
    movieYear = 2020;
  };
  delayprofile = {
    default = {
      tagNames = [ ];
      minimumCustomFormatScore = 13;
    };
    tagged = delay "retained" 2;
    priority = delay "priority" 1;
  };
  tag = {
    apinix-test = { };
    retained = { };
    source = { };
    priority = { };
  };
  qualitydefinition.${quality}.title = "Apinix";
  customformat.Preferred.specifications = {
    Title = {
      implementation = "ReleaseTitleSpecification";
      fields.value = "apinix";
    };
  }
  //
    lib.optionalAttrs (schema.resources.customformat.fieldsByImplementation ? LanguageSpecification)
      {
        Ukrainian = {
          implementation = "LanguageSpecification";
          fields.value = "Ukrainian";
        };
      };
  qualityprofile.Apinix = {
    inherit cutoff;
    items = choice cutoff;
  }
  // supported "qualityprofile" {
    scores.Preferred = 42;
    language = "Ukrainian";
  };
  rootfolder.${root} = supported "rootfolder" {
    name = "Music";
    defaultMetadataProfile = "Apinix";
    defaultQualityProfile = "Apinix";
  };
  metadataprofile.Apinix = lib.mapAttrs (
    _: choices: choice (lib.last choices)
  ) schema.resources.metadataprofile.choices;
}
