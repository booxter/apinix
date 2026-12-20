{
  lib,
  schema,
  root,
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
  cutoff = application.cutoff or quality;
in
{
  tag = {
    apinix-test = { };
    retained = { };
  };
}
// lib.optionalAttrs (schema.resources ? rootfolder) {
  qualitydefinition.${quality}.title = "Apinix";
  customformat.Preferred.specifications.Title = {
    implementation = "ReleaseTitleSpecification";
    fields.value = "apinix";
  };
  qualityprofile.Apinix = {
    scores.Preferred = 42;
    inherit cutoff;
    items = choice cutoff;
  };
  rootfolder.${root} = lib.optionalAttrs schema.resources.rootfolder.update {
    name = "Music";
    defaultMetadataProfile = "Apinix";
    defaultQualityProfile = "Apinix";
  };
}
// lib.optionalAttrs (schema.resources ? metadataprofile) {
  metadataprofile.Apinix = {
    primaryAlbumTypes = choice "Album";
    secondaryAlbumTypes = choice "Studio";
    releaseStatuses = choice "Official";
  };
}
