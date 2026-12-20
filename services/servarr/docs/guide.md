# Servarr examples

## Add a download client or indexer

Open your service’s options and find `downloadclient` or `indexer`.
Expand the implementation you use. Copy its `implementation` line and
set the fields you want to manage. Keep quotes around names with dots,
such as `fields."seedCriteria.seedRatio"`.

Nix checks known field names. Some fields have no published type.
The service validates their values. If it accepts a change but returns
a different value, Apinix reports the field that still differs.

Keep [passwords and API keys in files](secrets.md). For an indexer,
set `downloadClient` to the name of a download client.
In Prowlarr, `appProfile` selects a sync profile by name. If several
templates share an implementation, choose one when creating the indexer.
For example, set `templateName = "Generic Newznab";` or use
`fields.definitionFile` for a Cardigann definition.

## Score a custom format

This adds 42 points to Radarr's **Any** profile for releases whose title
matches `REMASTERED`. Other scores stay as they are.

```nix
--8<-- "examples/servarr/format.nix"
```

Each specification is one condition. Expand a condition under
`customformat` or `autotagging` in the options. Give it a unique name,
such as `Title` above. For a list of choices, use the numbers shown beside
the labels.

## Match a profile or tag

Use a name or a numeric ID when a condition selects a tag, quality profile
or metadata profile. Apinix looks up the ID after creating any entries you
declared. For example, match Radarr’s **Any** profile with this condition.

```nix
--8<-- "examples/servarr/auto-tag.nix"
```

## Adjust a quality profile

The options list the built-in quality groups. For a profile you've
customized, use its current group names. Set `cutoff` to the quality
where upgrades should stop. Listing a few `items` changes just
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
