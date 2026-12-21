# Adding a service

Register the family in [default.nix](default.nix). Use
[lib/releases.nix](../lib/releases.nix) for package versions and schema builds.
Families in `configured` supply a NixOS module, checks, guide and examples.
The registry includes a family in `configured` when it defines `module`.
For API publication alone, supply just `schemas`. Register only the Python
entry points the family uses. [Seerr](seerr/default.nix) captures its inputs
in Nix and uses Python for translation and reconciliation.

## Python package

Set `python.root = ./python;` in the family definition. Use a standard
`src/` layout and register the adapters in `python/pyproject.toml`.
For example, Servarr declares three entry points in
[its package metadata](servarr/python/pyproject.toml).

```toml
[project.entry-points."apinix.discovery"]
servarr = "apinix_servarr.discovery"

[project.entry-points."apinix.runtime"]
servarr = "apinix_servarr.runtime"

[project.entry-points."apinix.schema"]
servarr = "apinix_servarr.schema"
```

Depend on `apinix-core` for the contract types. Put the engine and its
dependencies in the corresponding `discovery`, `schema` or `runtime` extra.
Keep imports light so each adapter works by itself. Nix reads these
extras and the `test` dependency group from `pyproject.toml`. Use plain
package names from the pinned Python package set.

Put tests under `python/tests/<component>/`.
For an extra command, register a script in `project.scripts` under the
corresponding entry point module. See [Jellyfin](jellyfin/python/pyproject.toml).

## Discovery

Use the packaged server to obtain OpenAPI and any missing metadata.
Take the server and its plugins from `servicePkgs`. Use `pkgs` for the
discovery tools and the NixOS test system.
Keep launch arguments, authentication and upstream conventions in the family.
Use the shared [server](../python/discovery/src/apinix_discovery/server.py) for local probes.

Store `openapi.json` under `upstream/<application>/<release>/`. Give
numbered APIs their own `v<number>/` directory. Servarr stores GET
responses keyed by route in `templates.json`, omitting private values.
Jellyfin stores the factory registrations in `stores.json`.

## Discovered OpenAPI

Use [capture.nix](../lib/capture.nix) for bundled YAML and TypeScript models.
Keep the original specification and extracted definitions in separate files.
The site publishes the original document when supplied and the discovered
OpenAPI used for translation. Enrichment is the only stage that can read
auxiliary captures. Put API facts such as field privacy, supported variants
and request constraints here. Translation gets only the published API and
version identifiers.

Associate models with operations only where the handler uses them. Record
their origin in `x-apinix-source`. Storage requirements and writable fields
need separate evidence. Keep Nix options and reconciliation rules out of
both documents.

Keep the supplied specification intact even when it is incomplete. Use
registered routes, declarations and public metadata from the same release
to fill gaps in the discovered document. Leave unknown types open.
Put a note in the family's `TODO.md` or by the workaround explaining what upstream
could publish or fix so we can retire it. Track follow-up separately.
Keep behavior such as credential storage and safe update ordering in the
adapter.

If another client needs the same fact, put it in the contract. For example,
describe inputs for creation and updates separately when the handlers differ.
Derive options from those operations. A password required by Apinix alone
must remain optional in the published API.

## OpenAPI extensions

Use standard OpenAPI first. Describe variants with `oneOf` and distinct
property values. Put examples on the corresponding response or field.
Keep upstream extensions such as `x-jellyfin-version` unchanged in place.

For each new extension, explain the upstream fact, why standard OpenAPI
cannot express it and who consumes it. Use the `x-apinix-` prefix and
update the [artifact check](../python/tests/test_artifacts.py).

- `x-apinix-source` identifies the route, declaration or registry behind
  a discovered model. OpenAPI has no structured provenance field. Reviewers
  use it to trace definitions and enrichment checks it for conflicting sources.
- `x-apinix-plugin-settings` maps Aurral plugin IDs to settings schema
  references. The ID is in the URL. A body discriminator cannot select a
  schema from a path parameter. The Aurral translator uses this mapping to
  generate options for each packaged plugin.

## Coverage

For each supported release, inventory the mounted routes and writable
fields. Cover all persistent configuration, including provisioning,
user-scoped settings and resource lifecycles. Check what each handler does.
An action can use GET and a read can use POST.

Make CI flag unreviewed operations. Link equivalent routes to the option
that covers them. Explain exclusions beside the classification, for example
statistics, playback history or a one-time scan. Record missing support
and upstream blockers in the family TODO. A route in the published API
alone does not mean users can manage it.

Test creation, changes and repeat application where applicable. Preserve
undeclared resources. Require explicit intent for removal.

## Offline translation

Implement `discover(source)` to produce the OpenAPI document. The shared
CLI validates and serializes it before calling `extract(api, release)`
in a separate build. Numbered APIs also receive the API version as a
third argument. Only enrichment receives a path to the captures.
Write Apinix models under `schemas/<application>/<release>/`.

In the package's `schema/` directory, declare [sections and collections](../python/schema/src/apinix_schema/resources.py).
Choose stable identities, describe writes and references, then call `validate`
before emitting each schema. Classify newly discovered endpoints explicitly.
Keep credentials out of generated files.

## Reconciliation

In `runtime/`, supply authentication and let `Service` handle ordinary resources.
Use a collection adapter for behavior that needs application logic, such as
installing a plugin. Select it by the declared `kind`. Keep policy needed by
both adapters in the package's `shared.py`.

Preview must plan without writing. Preserve omitted settings, verify writes
against a fresh read and check that a second apply does nothing.

## Where the schema stops

- Servarr templates describe widgets. A text box can hold a string, an
  integer or a list. Ask upstream for value types and selector cardinality.
  Until then, keep those values open and retain published choices.
- Servarr request models include fields the server may ignore. Seek
  `readOnly` annotations or separate request models upstream. Report a
  mismatch after writing. A recursive option stays open at the cycle.
- An untagged delay profile is the default. Its tag IDs form a set. Apply
  priority after creation, when IDs exist. Preserve undeclared profile
  members and reorder qualities only when given the full list.
- Jellyfin's named configuration route omits the store-to-model mapping.
  Read it from the packaged factories. Ask upstream for request schemas
  per store and `format: password` on the credential properties in
  [the enrichment step](jellyfin/python/src/apinix_jellyfin/schema/openapi.py).
  Keep those properties file-only until the annotations are available.
- A Jellyfin plugin can have several installed versions. Check the states
  used by the adapter against the published enum. Installation and
  activation can require a restart between commands.

## Checks

Run `nix run .#update` and review both diffs. Exercise the packaged
service in a NixOS container. Run `nix fmt` and `nix flake check`. On macOS,
also build the relevant Linux checks on a configured builder.
