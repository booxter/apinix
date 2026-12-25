{
  services.radarr.apinix.resources = {
    tag.general = { };
    autotagging.myRule = {
      tagNames = [ "general" ];
      specifications.Profile = {
        implementation = "QualityProfileSpecification";
        fields.value = "Any";
      };
    };
  };
}
