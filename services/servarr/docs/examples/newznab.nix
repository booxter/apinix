{
  services.prowlarr.apinix.resources.indexer.News = {
    implementation = "Newznab";
    templateName = "Generic Newznab";
    enable = true;
    appProfile = "Manual";
    fields.baseUrl = "https://news.example.org";
    secretFiles.apiKey = "/run/secrets/news-api-key";
  };
}
