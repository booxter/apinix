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
  };
}
