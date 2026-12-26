{
  services.radarr.apinix.resources = {
    customformat.Preferred.specifications.Ukrainian = {
      implementation = "LanguageSpecification";
      fields.value = "Ukrainian";
    };
    qualityprofile.Any = {
      language = "Original";
      scores.Preferred = 42;
    };
  };
}
