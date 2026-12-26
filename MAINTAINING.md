# Maintaining Apinix

## Standalone releases

The Git tag sets the version for all wheels and the Linux amd64 image.
To build and check a release locally without publishing it, run

```sh
nix build --impure -f nix/release.nix --argstr tag v1.2.3
```

Pushing a tag such as `v1.2.3` publishes the image to GHCR, updates
`latest` and attaches the wheels to a GitHub release. Prereleases such as
`v1.2.3rc1` skip `latest`. Use `a1`, `b1` or `rc1` for the first alpha,
beta or release candidate.

Ordinary flake builds use `0.0.0.dev0`.

## Package releases

Discovery and schema generation require an exact package match. CI also
uses strict matching for integration tests, historical releases, channel
checks and documentation examples. Keep the CLI and documentation defaults
on the newest supported package in Nix version order. The module follows
the configured package and may fall back only to an older schema. See the
[version guide](docs/guides/versions.md) for selection and warning settings.

Run `nix run .#list-releases` to see local pins. Use
`nix run .#check-releases` to check for missing versions and
`nix run .#update-releases -- radarr` to add them for one application.
Omit the application to update all services.

These commands use [Multiverse](https://github.com/fzakaria/nixpkgs-multiverse)
for unstable history and the latest snapshot of each supported stable
channel. A superseded stable-only version may be missing. Keep the
supported channels and the release date of the oldest supported channel together
in `nix/releases/channels.nix`. Keep existing pins when a channel moves on.

Pull requests test changed pins. The weekly run checks the Multiverse
inventory, evaluates NixOS on each channel and tests every pinned release.
For a specific revision, use
`nix run .#add-release -- radarr --rev <full-nixpkgs-commit>`.

To repeat discovery and run NixOS tests for a pinned release, replace
`<version>` with a version from `list-releases` and run

```sh
nix build --no-link --impure -f nix/ci/release.nix \
  --argstr service radarr --argstr version '<version>'
```

Keep discovery fixes with the affected service. Select a fix by the
dependency or feature that requires it and use the stock package at runtime.

## Compatibility and retirement

Run `nix run .#list-compatibility` to see which releases use each
discovery fix and package test exception. The command
reads the checkout offline.

If an old package cannot build because its own tests have expired, list
the affected version in the family's `skipPackageChecks` and explain why.
The release job still repeats discovery and runs the NixOS tests.

To retire a release, remove its pin and both generated directories.
Run `nix flake check` and remove any unused dependency
fix, fixture or operation classification it reports. Check the inventory
again before deleting anything shared with another application.

## Updating and testing

| Change | Command |
| --- | --- |
| Package upgrade | `nix run .#update` |
| Discovery only | `nix run .#update-upstream` |
| Translation only | `nix run .#update-schemas` |

Review `services/<family>/upstream/` for server changes and sensitive
values, then review `schemas/` for option changes. The combined command
translates the fresh capture. When running the steps separately, add new
upstream files to Git before translation so Nix can see them.

Translation runs locally on macOS and Linux. Discovery needs a Linux
builder. To consume an extracted API independently, run
`nix build .#radarr-upstream` and look under `result/<release>/v3/`.
The corresponding `radarr-schema` package reads the committed artifacts.

The `schema` check compares offline translation with the committed schemas.
Each Linux `upstream-<service>` check compares two independent captures with each
other and with the committed upstream files. See the
[Servarr notes](services/servarr/README.md) for Swagger and API checks.

## Update the website

Generate configuration references for each supported package and API.
Use evaluated NixOS options for paths, types and defaults, and the settings
model for CLI fields and constraints. Share section layout, entry matching
rules and implementation field tables. Leave unknown types unspecified and
distinguish creation requirements from requirements for every declaration.

Keep field inventories in generated references. Use names in handwritten
guides, examples and recommendations wherever Apinix can resolve them.
Retain supported ID fields in the generated references.

Run `nix run .#docs-serve` and open [the local site](http://127.0.0.1:8000/).
Stop and restart the command after edits. To build without serving, run
`nix build .#docs`.

Keep guides short. Start with a task and a working example. Leave
application release numbers out of the text. The site generates the
service list and API options from the same modules and schemas users get.

- Put general guides in `docs/guides/` and link them in `nix/docs/default.nix`.
- Put shared advice for a family in `services/<family>/docs/guide.md`.
  The Examples tab appends `docs/<application>.md` when present.
- Add a standalone NixOS module in `services/<family>/docs/examples/<application>.nix`.
  The service page includes it automatically.
  Keep extra examples in that directory too. See `services/servarr/docs/radarr.md` for
  how to include them.

After changing a schema, check **NixOS options** and **CLI config** on
the affected service page. The site build reports missing CLI fields
with the page, section and field path. Compare the table with the page's
downloadable JSON Schema when investigating a failure.

Add new files to Git so Nix sees them. Run `nix flake check` to check
the examples, option coverage and site links. Run
`nix build --no-link .#checks.x86_64-linux.docs-browser` for navigation,
search and implementation field tables. Only commit the sources.
The workflow publishes the site after checks pass on `main`.
