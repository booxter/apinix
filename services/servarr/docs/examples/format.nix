{
  services.radarr.apinix.resources = {
    customformat.Preferred.specifications.Title = {
      implementation = "ReleaseTitleSpecification";
      fields.value = "REMASTERED";
    };
    qualityprofile.Any.scores.Preferred = 42;
  };
}
