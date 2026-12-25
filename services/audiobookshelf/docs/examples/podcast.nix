{
  services.audiobookshelf.apinix.resources = {
    libraries.Podcasts = {
      mediaType = "podcast";
      folders = [ { fullPath = "/srv/podcasts"; } ];
    };
    podcasts."/srv/podcasts/News" = {
      libraryName = "Podcasts";
      media = {
        metadata = {
          title = "News";
          feedUrl = "https://example.org/news.xml";
        };
        autoDownloadEpisodes = true;
        maxEpisodesToKeep = 10;
      };
    };
  };
}
