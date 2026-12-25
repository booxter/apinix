{
  services.audiobookshelf.apinix.resources = {
    libraries.Audio = {
      folders = [ { fullPath = "/srv/audiobooks"; } ];
      settings.audiobooksOnly = true;
    };
    users.alice = {
      passwordFile = "/run/secrets/alice";
      isActive = true;
      permissions.accessAllLibraries = false;
      libraryNames = [ "Audio" ];
    };
  };
}
