## Score a custom format

This sets Radarr's **Any** profile to the movie’s original language and
adds 42 points for releases with Ukrainian audio. Other scores stay as
they are.

```nix
--8<-- "examples/servarr/format.nix"
```

Each specification is one condition. Expand a condition under
`customformat` or `autotagging` in the options. Give it a unique name,
such as `Ukrainian` above. The condition’s `fields.value` selects the
audio language to match. The profile’s `language` sets the language
Radarr looks for by default.

Use `settings.ui.movieInfoLanguage = "Ukrainian";` to choose the
language for movie details independently of the profile.

## Match a profile or tag

Select a tag by its label or a profile by its name. For example, this
condition matches Radarr’s **Any** profile.

```nix
--8<-- "examples/servarr/auto-tag.nix"
```

--8<-- "examples/servarr/quality.md"

--8<-- "examples/servarr/imports.md"
