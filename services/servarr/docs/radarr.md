## Score a custom format

This sets Radarr's **Any** profile to the movie’s original language and
adds 42 points for releases with Ukrainian audio. Other scores stay as
they are.

```nix
--8<-- "examples/servarr/format.nix"
```

Each specification is one condition. Expand a condition under
`customformat` or `autotagging` in the options. Give it a unique name,
such as `Ukrainian` above. The language name resolves to ID 32 in
Radarr and 30 in Sonarr for this condition.

You can also write `language = { id = -2; name = "Original"; };` for
the profile. If you supply both fields, they must agree.

## Match a profile or tag

Use a name or a numeric ID when a condition selects a tag, quality profile
or metadata profile. Apinix looks up the ID after creating any entries you
declared. For example, match Radarr’s **Any** profile with this condition.

```nix
--8<-- "examples/servarr/auto-tag.nix"
```

--8<-- "examples/servarr/quality.md"
