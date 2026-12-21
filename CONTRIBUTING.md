# Contributing

Use `nix develop` for local tooling. Run `nix fmt` and `nix flake check`
before submitting a change. The shell includes the installed commands,
entry points and test dependencies. Python reads your edits from each
project's `src/` directory. Run `pytest` from a project directory, or run
all Python suites from the repository root.

```sh
pytest --import-mode=importlib python/*/tests services/*/python/tests \
  python/tests services/*/tests/test_upstream.py
```

## Update the website

Run `nix run .#docs-serve` and open [the local site](http://127.0.0.1:8000/).
Stop and restart the command after edits. To build without serving, run
`nix build .#docs`.

Keep guides short. Start with a task and a working example. Leave
application release numbers out of the text. The site generates the
service list and API options from the same modules and schemas users get.

- Put general guides in `docs/guides/` and link them in `nix/docs.nix`.
- Put shared advice for a family in `services/<family>/docs/guide.md`.
- Add a standalone NixOS module in `docs/examples/<application>.nix`
  under the family directory. The service page includes it automatically.
  Keep extra examples in that directory too. See the Servarr guide for
  how to include them.

Add new files to Git so Nix sees them. Run `nix flake check` to check
the examples, option coverage and site links. Only commit the sources.
The workflow publishes the site after checks pass on `main`.

## Add a service

Follow the [service guide](https://github.com/booxter/apinix/blob/main/services/README.md)
to register a family.
The projects in `python/` provide shared types, reconciliation and schema
generation. Each family owns its Python package and NixOS tests.

### Integration contract

The discovery adapter exposes `discover(executable, source)`. Yield pairs
of relative filenames and JSON values. Preserve the original OpenAPI
document, including extensions. Keep auxiliary data in separate files.

Build the published OpenAPI from that release's captures. Enrich missing
request and response shapes, variants and credential annotations where
the handler or public metadata provides evidence. Record the source and
track missing upstream declarations in the family's TODO.md.
Use standard OpenAPI keywords wherever possible. Preserve upstream
extensions unchanged. Justify any new `x-apinix-*` extension in the
[service guide](https://github.com/booxter/apinix/blob/main/services/README.md#openapi-extensions) and add it
to the artifact check.

Translate only that published OpenAPI into an Apinix model. Keep ownership,
replacement safeguards and initial password policy in Apinix. Derive
creation requirements from the operation that creates the resource. Keep
references, file handling and reconciliation in Apinix. Call `validate`
against the document before emitting the model.

- Use a section for a single settings object. For a collection, distinguish
  the key users declare (`identity`) from the server ID (`identifier`).
  Read its type from the GET response schema.
- Describe how to read a complete list, including its envelope and page
  fields. Set `insert` and `write` only for supported operations.
- Use a variant when a discriminator selects a template. Declare the field
  names used to store each option and its value. Grouped variants also
  need a member identity.
- Use `parts` for fields read with the parent but written separately. Use
  `children` for individually addressed objects. The last key selects the
  path, and the parent ID and optional outer key become query parameters.

The runtime adapter exposes `run(url, declaration, key, state, *, preview)`.
Supply authentication and delegate to `Service.run`. Check custom
capabilities before reading. Planning and preview must be safe to retry.
Read children of new parents once their IDs exist. Reserve finalizers for
work that needs the applied state, such as ordering newly created profiles.

Keep custom lifecycles such as plugin installation in the adapter. Test
shared behavior with a synthetic API in `python/runtime/tests/test_engine.py`.

### Package releases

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

Run the NixOS tests and repeat discovery for one pinned release with
`nix build --no-link --impure -f nix/test-release.nix --argstr service radarr --argstr version <version>`.
Commit its pin and capture together, then the generated schema separately.
Keep discovery fixes with the affected service. Select a fix by the
dependency or feature that requires it and use the stock package at runtime.

### Compatibility and retirement

Run `nix run .#list-compatibility` to see which releases use each
implementation, discovery fix and package test exception. The command
reads the checkout offline.

Use the captured HTTP methods and paths to decide which resources to
offer. Reserve a separate implementation for a change in architecture,
such as a router change. Resolve the differences during enrichment so
translation and reconciliation can stay shared.

If an old package cannot build because its own tests have expired, list
the affected version in the family's `skipPackageChecks` and explain why.
The release job still repeats discovery and runs the NixOS tests.

To retire a release, remove its pin and both generated directories.
Run `nix flake check` and remove any unused implementation, dependency
fix, fixture or operation classification it reports. Check the inventory
again before deleting anything shared with another application.

### Updating and testing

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

For Servarr, the build reads OpenAPI from each packaged assembly and starts
a temporary server to discover provider fields. It never contacts your
running services. If SwaggerGen changes, put the matching CLI source hash,
target framework, NuGet dependencies and any patches together in
`services/servarr/discovery/swagger/<version>/`.
The `schema` check compares offline translation with the committed schemas.
The Linux `upstream` check compares two independent captures with each
other and with the committed upstream files.

Each API gets a NixOS check named `<application>-v<version>`. On Darwin,
use a Linux builder, for example
`nix build --no-link .#checks.x86_64-linux.sonarr-v5`.
If an API cannot be tested, list its number in the application's
`untested` list in `services/servarr/applications.nix`
and document why.

Start with a small, independently testable resource. Use the upstream
API specification and live metadata for writable fields, types, sensitivity
and constraints. Seek corrections upstream. Leave unknown types open and
report ambiguous selections. Let the server reject invalid requests and
use read-back to surface ignored changes.

Keep local rules for operations the schema cannot describe, such as
matching existing objects and preserving unmanaged state. Document any
exception needed to keep credentials private. Test it on the packaged server.

Include a NixOS test that applies the declaration to the real service,
checks convergence and corrects drift without changing unmanaged fields.
