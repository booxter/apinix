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
--8<-- "examples/servarr/format.nix"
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
--8<-- "examples/servarr/delay.nix"
```

To control priority, number the tagged profiles from 1 without gaps.
Other profiles keep their relative order. The default stays last.
Leave out `order` to keep the server's order.

For new Lidarr delay profiles, supply a list of protocol `items`.
See the [Lidarr options](../services/lidarr.md) for the available fields.
