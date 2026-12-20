# Match entries

Use `settings` for a single value, such as the way dates appear.
Use `resources` for a collection of entries, such as tags or folders.

## Choose a key

The service's option page tells you what to use as a key. For a tag,
use its label. An empty set means “make sure this exists”.

```nix
apinix.radarr.resources.tag.family = { };
```

For some entries the key is just a local label. In this example,
Apinix finds the mapping by `host` and `remotePath`. You can change
`localPath` without creating a new mapping.

```nix
apinix.radarr.resources.remotepathmapping.downloads = {
  host = "downloader";
  remotePath = "/downloads/";
  localPath = "/srv/downloads/";
};
```

The local directory must exist. Include the trailing slash on both paths.

Changing a matching field selects a different entry. Apinix leaves
the original in place. If several entries match, it stops before writing.

## Refer to another entry

Prefer a name when the option page offers one. For example, `tagNames`
takes labels and `tags` takes numeric IDs. Set only one of the two.
Apinix looks up existing entries and creates any you also declared
before using their IDs.
