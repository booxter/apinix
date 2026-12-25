let
  book = "your-library-item-id";
in
{
  services.audiobookshelf.apinix.resources = {
    collections.Favorites = {
      libraryName = "Audio";
      books = [ book ];
    };
    playlists.Drive = {
      libraryName = "Audio";
      items = [ { libraryItemId = book; } ];
    };
    feeds.stories = {
      entityType = "libraryItem";
      entityId = book;
      serverAddress = "https://books.example.org";
    };
    shares.${book} = {
      slugFile = "/run/secrets/book-share";
      expiresAt = 0; # Never expires
      isDownloadable = false;
    };
  };
}
