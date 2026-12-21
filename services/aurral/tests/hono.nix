{
  settings = {
    server = {
      integrations.prowlarr.indexers."1".priority = 27;
      qualityProfile.intervalDays = 6;
      inbox.news = false;
    };
  };
  onboard = ''
    post("onboarding/complete", owner)
  '';
  verify = "and .inbox.news == false";
}
