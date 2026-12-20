# Apinix

Apinix turns upstream API schemas into typed NixOS settings and applies
declared values to running applications.

The NixOS service module remains responsible for installing and starting
the application. Apinix owns only the settings you declare.

## Supported settings

Use `apinix.<application>.settings.<section>.<field>`. The generated
schemas list the available sections and fields for [Lidarr](services/servarr/schemas/lidarr),
[Prowlarr](services/servarr/schemas/prowlarr), [Radarr](services/servarr/schemas/radarr)
and [Sonarr](services/servarr/schemas/sonarr). Each installed application
must match the version in its schema.

Schema regeneration discovers Servarr configuration sections with both
read and update endpoints. Apinix skips sections without writable fields
and excludes `host` and `general` because they contain credentials and
connection settings.

CI compares the generated collections with each upstream API's writable
top-level routes. Library contents, searches, commands, manual imports
and release grabs are outside Apinix's scope. Sonarr v3's deprecated
language profile endpoints accept writes without persisting them.

## Tags

Declare tags by label on any supported application. An empty attribute set
means the tag should exist.

```nix
apinix.radarr.resources.tag = {
  anime = { };
  family-hd = { };
};
```

Use lowercase ASCII letters, digits and hyphens. Apinix creates missing
tags and leaves other tags alone. Renaming a declaration creates the new
tag and keeps the old one. Removing a declaration leaves the tag in place.

## Root folders

Declare existing writable directories by their absolute paths. Radarr and
Sonarr can register a directory. Lidarr can also update folder settings.
Supply a name and valid metadata and quality profiles for a new Lidarr folder.

```nix
apinix.radarr.resources.rootfolder."/media/movies" = { };
```

Apinix never deletes folders or moves files when declarations change.

## Quality definitions

Use the built-in quality name as the key. For example,
`apinix.radarr.resources.qualitydefinition."Bluray-720p".title = "HD";`
changes its display title. Only existing qualities can be managed.

## Profiles

Select qualities and groups by their names in the server's profile template.
Partial lists preserve existing choices and order. A complete quality list
sets the order. Use a profile name or its numeric ID for a reference.

```nix
apinix.lidarr.resources = {
  qualityprofile.Music = {
    cutoff = "Lossless";
    items = [ { name = "Lossless"; allowed = true; } ];
  };
  rootfolder."/media/music" = {
    name = "Music";
    defaultMetadataProfile = "Standard";
    defaultQualityProfile = "Music";
  };
};
```

Lidarr metadata profiles accept the same named choices under
`primaryAlbumTypes`, `secondaryAlbumTypes` and `releaseStatuses`.

## Custom formats

Declare specifications by name. Use the implementation and fields from
`customformat/schema`. A profile can score an existing format or one
declared alongside it. Unspecified rules and scores are preserved.

```nix
apinix.radarr.resources = {
  customformat.Preferred.specifications.Title = {
    implementation = "ReleaseTitleSpecification";
    fields.value = "REMASTERED";
  };
  qualityprofile.Any.scores.Preferred = 42;
};
```

## Providers

Use the implementation and field names from the running service's
`/<resource>/schema` endpoint under the selected API version. Apinix
supports download clients, indexers, notifications (`connection` on Sonarr
v5), metadata providers, Prowlarr applications and indexer proxies, and
library import lists. Use the existing name for built-in metadata providers,
for example `metadata."Kodi (XBMC) / Emby".enable = true;`.

```nix
apinix.radarr.resources.notification.local = {
  implementation = "Webhook";
  onGrab = true;
  fields.url = "http://127.0.0.1:9000/events";
  secretFiles.password = "/run/secrets/webhook-password";
};
```

Use `tagNames` in place of numeric `tags`, or `defaultTagNames` for Lidarr root
folders. Indexers can select a download client by `downloadClient`. Referenced
entries must already exist or be declared in the same configuration.

Only put public values in `fields`. They enter the Nix store. Supply private
values through absolute runtime paths in `secretFiles`. The systemd unit
loads those files as credentials. Preview needs permission to read them
and the service's private state.

Providers mask saved secrets. Apinix records keyed fingerprints of successful
writes and reapplies credentials when the file contents or provider ID change.
It cannot detect a change from one masked value to another on the server.

## Rules, profiles and filters

- Prowlarr's `appprofile` entries are keyed by name. Use `appProfile`
  on an indexer to select one.
- `autotagging` rules take `tagNames` and named `specifications` like
  custom formats. Choose implementations from `autotagging/schema`.
- `releaseprofile` uses the profile name on Radarr and Sonarr. Use
  `indexer` for a single indexer or `indexerNames` on Sonarr v5.
  On Lidarr, Apinix matches both `required` and `ignored` terms.
  Supply both lists, using `[ ]` for an empty one.

### Matching unnamed entries

The Nix key is a local label for the following resources. Apinix matches
the declared fields below against the server. Changing those fields
selects a different entry and leaves the original in place. Ambiguous
matches fail before writes.

| Resource | Matching fields |
| --- | --- |
| `customfilter` | `type` and `label` |
| `remotepathmapping` | `host` and `remotePath` |
| `exclusions` on Radarr | `tmdbId` |
| `importlistexclusion` on Sonarr | `tvdbId` |
| `importlistexclusion` on Lidarr | `foreignId` |
| `releaseprofile` on Lidarr | `required` and `ignored` |
| `delayprofile` | Set of `tagNames` or numeric `tags` |

Use directory paths with trailing separators for remote path mappings.
The local directory must exist.

```nix
apinix.radarr.resources = {
  remotepathmapping.downloads = {
    host = "downloader";
    remotePath = "/downloads/";
    localPath = "/srv/downloads/";
  };
  exclusions.example = {
    tmdbId = 12345;
    movieTitle = "Example";
    movieYear = 2020;
  };
};
```

### Delay profiles

An empty tag list selects the built-in default, which always stays last.
Give tagged profiles consecutive `order` values starting at 1 to move
them to the front. Unranked profiles keep their relative order. Omit
`order` everywhere to leave ordering to the server.

```nix
apinix.sonarr.resources = {
  tag.priority = { };
  delayprofile.default = {
    tagNames = [ ];
    torrentDelay = 15;
  };
  delayprofile.fast = {
    tagNames = [ "priority" ];
    enableTorrent = true;
    enableUsenet = true;
    preferredProtocol = "usenet";
    order = 1;
  };
};
```

Lidarr 3.1.6.5079 requires a protocol `items` list for new profiles.
Its shipped OpenAPI document still describes the old flat fields.
The [tested fixture](services/servarr/tests/fixtures/resources.nix)
shows the protocol names and fields.

## API versions

Apinix uses the schemas for the exact version of `services.<application>.package`.
It defaults to the highest API version covered by the NixOS tests. The
selected API determines both the available settings and the request paths.

For example, Sonarr 5.0.0.2997 ships APIs v3 and v5. To keep using v3
instead of the v5 default, set the following option in your NixOS module.

```nix
apinix.sonarr.apiVersion = 3;
```

Remove the override to follow the default. Sonarr's `settings.ui.headerColor`
is available only on v5. Selecting an API without a matching schema fails
evaluation. An API excluded from integration tests requires explicit
selection and produces a warning.

## NixOS example

Add a local checkout to your flake inputs, adjusting the path as needed.

```nix
inputs.apinix.url = "path:/absolute/path/to/apinix";
```

Include the following entries in your existing `nixosSystem` modules list,
with `apinix` in scope from the flake outputs function.

```nix
apinix.nixosModules.default
{
  services.radarr.enable = true;
  apinix.radarr = {
    enable = true;
    apiKeyFile = "/run/secrets/radarr-api-key";
    settings.ui.showRelativeDates = false;
    settings.mediamanagement = {
      copyUsingHardlinks = true;
      recycleBinCleanupDays = 14;
    };
  };

  services.prowlarr.enable = true;
  apinix.prowlarr = {
    enable = true;
    apiKeyFile = "/run/secrets/prowlarr-api-key";
    settings.ui.showRelativeDates = false;
  };
}
```

Provision each application's existing API key as a plain text file at
runtime. Apinix connects over loopback on the service's configured port.

Apinix applies settings at boot. To check for drift and apply changes
on demand, substitute the application name in these Radarr commands.

```sh
apinix-radarr-preview
systemctl start apinix-radarr.service
```

Omit a setting or set it to `null` to leave its current value alone.
Removing a declaration does not reset the setting.

Apinix validates the full declaration before writing. It updates settings
first, then applies collections. It reads back changes to verify them.
If the server rejects a later write, earlier changes remain in effect.
