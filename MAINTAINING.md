# Maintaining Apinix

## Standalone releases

Keep the runtime, core and adapter versions in sync in their
`pyproject.toml` files. Build `nix build .#wheels` for the runtime wheels
with their installed catalogs. On Linux, `nix build .#image` produces a
Docker archive. Check both with the `wheels` and `image` flake checks.

A pushed tag matching `v<version>` publishes the Linux amd64 image to GHCR
and attaches the wheels to a GitHub release. Stable versions such as
`1.2.3` also update the image's `latest` tag. Prereleases keep only their
version tag. The workflow uses the repository token.

## Package releases

Run `nix run .#list-releases` to see local pins. Use
`nix run .#check-releases` to check for missing versions and
`nix run .#update-releases -- radarr` to add them for one application.
Omit the application to update all services.

These commands use [Multiverse](https://github.com/fzakaria/nixpkgs-multiverse)
for unstable history and the latest snapshot of each supported stable
channel. A superseded stable-only version may be missing. Keep the
supported channels and the release date of the oldest supported channel together
in `nix/channels.nix`. Keep existing pins when a channel moves on.

Pull requests test changed pins. The weekly run checks the Multiverse
inventory, evaluates NixOS on each channel and tests every pinned release.
For a specific revision, use
`nix run .#add-release -- radarr --rev <full-nixpkgs-commit>`.

To repeat discovery and run NixOS tests for a pinned release, replace
`<version>` with a version from `list-releases` and run

```sh
nix build --no-link --impure -f nix/test-release.nix \
  --argstr service radarr --argstr version '<version>'
```

Commit its pin and capture together, then the generated schema separately.
Keep discovery fixes with the affected service. Select a fix by the
dependency or feature that requires it and use the stock package at runtime.

## Compatibility and retirement

Run `nix run .#list-compatibility` to see which releases use each
implementation, discovery fix and package test exception. The command
reads the checkout offline.

If an old package cannot build because its own tests have expired, list
the affected version in the family's `skipPackageChecks` and explain why.
The release job still repeats discovery and runs the NixOS tests.

To retire a release, remove its pin and both generated directories.
Run `nix flake check` and remove any unused implementation, dependency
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

Run `nix run .#docs-serve` and open [the local site](http://127.0.0.1:8000/).
Stop and restart the command after edits. To build without serving, run
`nix build .#docs`.

Keep guides short. Start with a task and a working example. Leave
application release numbers out of the text. The site generates the
service list and API options from the same modules and schemas users get.

- Put general guides in `docs/guides/` and link them in `nix/docs.nix`.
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
search and provider tables. Only commit the sources.
The workflow publishes the site after checks pass on `main`.
