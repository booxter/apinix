{
  services.audiobookshelf.apinix.resources.shares."your-library-item-id" = {
    slugFile = "/run/secrets/book-share";
    expiresAt = 0; # Never expires
    isDownloadable = false;
  };
}
