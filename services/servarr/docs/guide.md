# Servarr examples

## Add a download client or indexer

Start with an entry in the application that works. Find its implementation
and field names in the application's API, for example at
`/api/v3/downloadclient/schema` for Radarr. Use the implementation name
exactly as shown.

Put public values in `fields` and [passwords in files](secrets.md).
For an indexer, set `downloadClient` to the name of a download client.
In Prowlarr, `appProfile` selects a sync profile by name.

## Score a custom format

This adds 42 points to Radarr's **Any** profile for releases whose title
matches `REMASTERED`. Other scores stay as they are.

```nix
apinix.radarr.resources = {
  customformat.Preferred.specifications.Title = {
    implementation = "ReleaseTitleSpecification";
    fields.value = "REMASTERED";
  };
  qualityprofile.Any.scores.Preferred = 42;
};
```

A specification is one condition. Use `customformat/schema` for custom
formats and `autotagging/schema` for automatic tags. Give each condition
a unique name, such as `Title` above.

## Adjust a quality profile

Use the quality names shown in the application. Set `cutoff` to the
quality where upgrades should stop. Listing a few `items` changes just
those choices. List every item to change their order.

## Choose which downloads wait

An empty tag list selects the built-in delay profile. A tagged profile
applies to entries with those tags.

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

To control priority, number the tagged profiles from 1 without gaps.
Other profiles keep their relative order. The default stays last.
Leave out `order` to keep the server's order.

Lidarr 3.1.6.5079 uses a list of protocol `items` for new delay profiles.
Its published API description still shows the older fields. Use the
[Lidarr options](../services/lidarr.md) for the fields Apinix accepts.
