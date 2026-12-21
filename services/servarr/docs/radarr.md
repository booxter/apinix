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

--8<-- "examples/servarr/quality.md"
