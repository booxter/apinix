# Adding a service

Read the [architecture guide](../ARCHITECTURE.md) first. Start with a
small resource you can exercise against the packaged service.

Register the family in [default.nix](default.nix). Use
[the release registry](../nix/releases/registry.nix) for package versions
and schema builds. For a single application, the registry uses the family
name as the service name. The NixOS module defaults to the same family.
Families such as Servarr set `applications` and `family` explicitly.
Families in `configured` supply a NixOS module, checks, guide and examples.
The registry includes a family in `configured` when it defines `module`.
For API publication alone, supply just `schemas`. Register only the Python
entry points the family uses. [Seerr](seerr/default.nix) captures its inputs
in Nix and uses Python for translation and reconciliation.

## Python package

Set `python.root = ./python;` in the family definition. Use a standard
`src/` layout and register the entry points in `python/pyproject.toml`.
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
Keep imports light so each entry point works by itself. Nix reads these
extras and the `test` dependency group from `pyproject.toml`. Use plain
package names from the pinned Python package set.

Put tests under `python/tests/<component>/`.
For an extra command, register a script in `project.scripts` under the
corresponding entry point module. See [Jellyfin](jellyfin/python/pyproject.toml).

Package the translated models and version index with the family. Derive the
index from the same release registry used by Nix. Include all families in
the standalone CLI, development shell and aggregate coverage tests. Give
each integration test just the runtimes it uses. Seerr, for example, also
provisions Jellyfin.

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

Use the [discovery helpers](../nix/discovery/default.nix) for bundled YAML and TypeScript models.
For a Python discovery module, implement `discover(executable, source)`
and yield pairs of relative filenames and JSON values.

## Enrichment and translation

Implement `discover(source)` to produce the OpenAPI document. The shared
CLI validates and serializes it before calling `extract(api, release)`
in a separate build. Numbered APIs also receive the API version as a
third argument. Only enrichment receives a path to the captures.
Write Apinix models under `schemas/<application>/<release>/`.

In the package's `schema/` directory, declare [sections and collections](../python/schema/src/apinix_schema/resources.py).
Choose stable identities, describe writes and references, then call `validate`
before emitting each schema. Classify newly discovered endpoints explicitly.
Keep credentials out of generated files.
See the [schema reference](../SCHEMA.md) for OpenAPI extensions, field
constraints and the distinction between live choices and local references.
When correcting an upstream description, record the evidence and the
condition for removing the correction in the family's `TODO.md` or an
inline TODO. Follow up with upstream separately.

- Use a section for a single settings object. For a collection, distinguish
  the key users declare (`identity`) from the server ID (`identifier`).
  Read its type from the GET response schema.
- Specify pagination and select an envelope if several arrays are present.
  Set `insert` and `write` only for supported operations.
- Some entries have different settings depending on their type. A Webhook
  notification needs a URL, while Email needs a mail server. Record which
  field selects the type (`implementation` in Servarr) and how the API
  stores each field's name and value. For a group of conditions such as
  custom format specifications, also record how to match each condition.
  See the [Radarr example](../GLOSSARY.md#radarr-example).
  In the generated schema, `fieldLayout.selector` names the field that
  chooses the implementation. `fieldsByImplementation.Webhook` describes
  the available fields. `templatePath` tells the runtime where to fetch
  the server's defaults when creating a notification.
- Use `parts` for fields read with the parent but written separately. Use
  `children` for individually addressed objects. The last key selects the
  path, and the parent ID and optional outer key become query parameters.
- Use `paired_settings` for resources with separate create and update
  requests. Use `RequestFields.parameter` for path and query inputs.

## Reconciliation

The runtime module exposes `run(url, declaration, key, state, *, preview)`.
Supply authentication and delegate to `Service.run`. Check custom
capabilities before reading. Planning and preview must be safe to retry.
Read children of new parents once their IDs exist. Reserve finalizers for
work that needs the applied state, such as ordering newly created profiles.

Select resource handlers by `kind`. Put policy shared by translation
and runtime in the family's `shared.py`. See the [Servarr](servarr/README.md)
and [Jellyfin](jellyfin/README.md) examples.

For first-time setup, check the server's identity and initialization state
through its API. Refuse to provision an initialized server or overwrite a
saved key. If setup stops after initialization, let the operator provide
the existing key and resume normal reconciliation.

For [private inputs](../SCHEMA.md#private-inputs), keep fingerprints of
masked credentials only after successful writes. Respect creation-only
fields and explicit opt-ins for password changes. Treat paths as public
and pass absolute paths as strings through Nix.

## Checks

Run `nix run .#update` and review both diffs. Add a route inventory check
that fails on unreviewed operations. Include user settings, provisioning
and operations whose HTTP method hides a state change. Link supported
operations to their options, explain exclusions such as playback history
or one-time scans, and track missing support separately.

Add a `tests/validation.json` array to the service family. Give each case
a unique `name`, a boolean `valid` and a `declaration` containing settings
or resources. See [Servarr's examples](servarr/tests/validation.json).
Choose examples that apply to every supported application and release
in the family. Pair a realistic declaration with one small change that
should make it invalid.

The [generator](../nix/checks/validation/generate.py) derives cases from
each translated model. Extend it for shared rules such as field bounds
or collection shapes. Keep examples of service behavior and past bugs
in the handwritten file so they can catch mistakes in the model itself.
A second derivation combines both sets for the
[declaration checks](../CONTRIBUTING.md#check-declaration-validation).
These run offline. Test references that depend on live data in the resource handler.

Test shared reconciliation rules with a synthetic API in the
[engine tests](../python/runtime/tests/test_engine.py). Keep service behavior
in the family tests, such as Audiobookshelf deleting an empty playlist.

For readback tests, let successful writes change what the next read returns.
Use [serve_json](../python/testing/src/apinix_http/__init__.py) to serve a
mutable object. Use `replace_json` for a full replacement so a missing field
stays missing. The [Servarr tests](servarr/python/tests/runtime/test_cli.py)
also exercise a server that accepts a write and ignores it. Script response
sequences when the sequence matters, such as recovery after a failed read.

Use recognizable synthetic secrets in failure tests. Check both output
streams for leaks in text and JSON reports, failed requests, validation
errors and references from other collections.

Run NixOS tests against the packaged service. Use a container unless the
test needs its own kernel. Check that preview leaves
state untouched, apply changes the intended fields, and a second apply
reports no changes. Introduce drift through the API and verify that
reconciliation preserves unmanaged values. For removable resources, check
that only explicit removal deletes an entry. Follow the
[release test instructions](../MAINTAINING.md#package-releases) for each
supported package.
