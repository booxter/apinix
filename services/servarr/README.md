# Maintaining Servarr integrations

The build reads OpenAPI from each packaged assembly and starts
a temporary server to discover provider fields. It never contacts your
running services. If SwaggerGen changes, put the matching CLI source hash,
target framework, NuGet dependencies and any patches together in
`services/servarr/discovery/swagger/<version>/`.

Each API gets a NixOS check named `<application>-v<version>`. On Darwin,
use a Linux builder, for example
`nix build --no-link .#checks.x86_64-linux.sonarr-v5`.
If an API cannot be tested, list its number in the application's
`untested` list in `services/servarr/applications.nix`
and document why.

Swagger exposes some settings as integers. During discovery,
[`choices.fsx`](discovery/choices.fsx) reads their names and values from
the .NET and application enums. Check the settings handlers before adding
an enum, since an assembly can contain types the application doesn't use.

## Templates and profiles

- Servarr templates describe widgets. A text box can hold a string, an
  integer or a list. Ask upstream for value types and selector cardinality.
  Until then, keep those values open and retain published choices.
- Servarr request models include fields the server may ignore. Seek
  `readOnly` annotations or separate request models upstream. Report a
  mismatch after writing. A recursive option stays open at the cycle.
- An untagged delay profile is the default. Its tag IDs form a set. Apply
  priority after creation, when IDs exist. Preserve undeclared profile
  members and reorder qualities only when given the full list.
