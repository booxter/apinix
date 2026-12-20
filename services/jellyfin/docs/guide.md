# Jellyfin

Complete the setup wizard and create an API key in the Jellyfin dashboard.
Save it in the file named by [the example](../services/jellyfin.md).

## Server settings

Set just the options you want to manage. For example, this changes the
number of threads Jellyfin uses for trickplay images.

```nix
apinix.jellyfin.settings.system.TrickplayOptions.ProcessThreads = 4;
```

If you manage encoding settings here, leave
`services.jellyfin.forceEncodingConfig` disabled so NixOS won't overwrite
them when Jellyfin starts.
