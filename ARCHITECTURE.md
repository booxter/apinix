# How Apinix works

Apinix turns a packaged service's API into NixOS options and standalone
declaration schemas. Both frontends produce the same settings and resources
for one reconciler. Users can validate their configuration offline.

## Vocabulary

Radarr is a **service**. It shares code with Sonarr and other services in
the Servarr **family**. A **release** is a packaged version of a service.
For example, Radarr 7.0.3.10918 uses **API version** 3.

A **capture** records evidence from a release, such as its OpenAPI document
or the templates returned by its API. A **schema** describes the settings
and resources Apinix can manage. A **declaration** says which values the
user wants Apinix to manage.

```nix
services.radarr.apinix.resources.notification.local = {
  implementation = "Webhook";
  onGrab = true;
  fields.url = "https://example.org/events";
  secretFiles.password = "/run/secrets/webhook";
};
```

- A **section** holds one group of settings. A **resource** such as
  `notification` can have many **entries**. Here we declare one named `local`.
- The **identity** tells Apinix how to match an entry, here by name.
  The **identifier** is the server's ID for that entry.
- The **implementation** selects a type of notification. Webhook and Email
  have different **fields**. A **template** supplies the server's starting
  values for a new entry. Several templates can share an implementation.
- A **handler** is the code that manages a particular kind of resource.
  Keep **provider** specific to the service that uses the term. Servarr
  calls integrations like Webhook providers. Audiobookshelf metadata
  providers supply book information.
- A **rank** places a named entry at a specific position. When a collection
  declares a `rankField`, explicitly ranked entries occupy consecutive
  positions starting at 1. Unranked entries keep their relative order.
- **Provisioning** initializes a new server. **Reconciliation** brings a
  running server into agreement with the declaration.

Name values for what they contain and functions for what they do. For
example, distinguish a template path from a template, and credential paths
from credential contents. Keep upstream names and public configuration keys.

## From a package to options

1. **Capture** the original OpenAPI, if available, and any additional
   evidence from that release. Keep the documents separate in `upstream/`.
2. **Enrich** a copy or build a discovered OpenAPI from the captures.
   This is the only stage that reads auxiliary files such as captured
   templates. The website publishes the discovered API alongside the
   original when available.
3. **Translate** that same published API offline into the settings model
   under `schemas/`. The NixOS module and reconciler share this model so
   both use the same field definitions.
4. **Reconcile** the declared settings through the running service's API.
   Keep credentials out of captures, the Nix store, command lines and logs.
   Pass file paths through Nix and read credentials at runtime.

## Sensitive information

Treat credentials as sensitive even when the server displays them in plain
text. A **private collection** also protects every entry name and value,
including URLs and references. Keep this decision separate from how we
compare a field with the server's response.

Pass absolute runtime paths as strings through Nix. Paths are public.
Never read private files during evaluation or a build. Review captures,
generated schemas and examples before publishing them. Use synthetic
values in tests.

Keep private data out of arguments, environment variables, reports and
errors. Check preview and apply, including JSON output, failed requests,
validation errors and references from other collections. Test failures
with recognizable private values and check both output streams.

Preserve masked values on unrelated writes. Remember a fingerprint only
after successful reconciliation. Keep state private and avoid identifying
private entries in it. Respect creation-only fields and explicit opt-ins
for password changes. Apinix cannot control what the managed service
stores or logs.

`settingsFiles` supplies individual fields of a section in place of inline
`settings`. Load the entire field before validating the section and resolving
references. Strings default to text and other fields to YAML. Keep dedicated
credential paths under `settings`. Structured private values embed credentials
in the same way as private collections.

`resourceFiles` selects a private collection in place of `resources`.
Validate the source and reject overlapping declarations offline. During
preview and apply, read all private entries before planning so references
and removals see the complete declaration. A path selects YAML regardless
of filename. The expanded form also accepts an explicit format.

Derive embedded credentials from fields marked `secretFor` by dropping
the declaration key's `File` suffix. Restore that key for creation checks
and handlers. For implementation fields, use the selected schema and the
live field metadata. Partial updates and plugins may only reveal masked
fields during planning. Reject nested credential paths in private files.

## Standalone declarations

Package each family's translated models and version index in its Python package.
Derive the index from the same release registry used for Nix evaluation.
The CLI reads installed data and never runs Nix or discovery. Keep version
selection aligned with the shared fixtures.

YAML and JSON use the same field names as the NixOS declaration after
evaluation. Keep connection details, provisioning and state separate.
Generate editor schemas and examples from the same inputs. Test acceptance
and rejection across Nix, offline validation and JSON Schema.

## First-time provisioning

Use the service API for setup, including identity checks and key issuance.
Apinix reads supplied credentials and keeps private state of its own.
The service owns its configuration and database, even when the NixOS setup
unit starts a temporary server.

Provision once on a fresh server. Refuse an initialized server and never
overwrite a saved key. If setup stops after the server has been initialized,
the operator supplies an API key and continues with normal reconciliation.

## Configuration references

Generate both references for each supported package and API. Share the
section layout, resource matching rules and implementation field tables.
Use evaluated NixOS options for module paths, types and defaults. Use the translated
model for CLI fields and constraints, with examples in YAML. Keep unknown
types unspecified and distinguish requirements for creating an entry from
requirements for every declaration.

Check the rendered CLI tables against the JSON Schema shipped on the same
page. Cover nested fields, named entries, ordered lists and each implementation's
inline and file-backed fields. Keep field inventories out of handwritten
guides. Use names in guides, examples and recommendations wherever Apinix
can resolve them. Keep supported ID fields in the generated references.

## Where a rule belongs

Ask whether another API client would need the same fact. If so, express it
once in the discovered API. For example, when a server requires a password
on creation, use `required` on the creation request. If Apinix requires a
password to avoid sending an invitation, keep that decision in the resource handler.

Use the packaged release's registered routes, handlers, types and public
metadata as evidence. A stored field need not be writable. A sample value
doesn't establish a type or a complete list of choices. Leave unknown types
open and fail clearly if an operation is ambiguous. Record the source of
each correction and what would let us remove it in the family's `TODO.md`
or an inline TODO. Follow up with upstream separately.

Use the shared engine for ordinary reads and writes. Keep service-specific
behavior such as plugin installation in the family. Explain why each
exception is needed and test it with the packaged service. Extract a shared
abstraction when a second integration demonstrates the need.

## Family dependencies

Each service uses only its family's Python package for discovery,
translation, provisioning and reconciliation. Integration tests use the
same runtimes as the services they configure. For example, the Seerr
test also provisions Jellyfin, so it needs both runtimes.

Keep all family packages available in the standalone CLI, development shell
and aggregate coverage tests.

## Schema boundaries

### OpenAPI extensions

Prefer standard keywords. Describe variants with `oneOf` and distinct
property values. Put examples on the corresponding response or field.
Preserve upstream extensions at their original locations with their names
and values intact.

For each new `x-apinix-*` extension, document the upstream fact here,
explain why standard OpenAPI cannot express it and name its consumer.
Register it in the [artifact check](python/tests/test_artifacts.py).

- `x-apinix-source` identifies the route, declaration or registry behind
  a discovered model. OpenAPI has no structured provenance field. Reviewers
  use it to trace definitions and enrichment checks for conflicting sources.
- `x-apinix-named-ids` maps upstream names to wire values. OpenAPI 3.0
  lists enum values without their names. Request field translation keeps
  the mapping as `namedIds` for offline validation and normalization.
- `x-apinix-named-flags` maps upstream flag names to their bit values.
  OpenAPI has no way to describe combinations of bits in a number.
  Request field translation keeps this mapping as `namedFlags`.

### Internal settings model

The files under `services/*/schemas/` use Apinix vocabulary. Document
new keywords here and classify them in the
[artifact check](python/tests/test_artifacts.py) by how they affect Nix
options, validation, reconciliation or documentation. The OpenAPI
extension prefix applies only to OpenAPI documents.

`requiresEnabled` maps a declaration field to the collection whose entry
it names. Nix and the manifest loader require a declared entry and reject
an explicit `enabled = false`. The reconciler plans the named collection
first so the handler can check the entry's live state.

### Declaration JSON Schema

The CLI and website publish the same JSON Schema. Emit only keywords
from the declared dialect (currently Draft 7). Translate constraints
and annotations where possible, such as `example` into `examples`.
Keep runtime instructions and discovery metadata out of the result.
For example, a profile name can require a nonempty string offline.
Only the reconciler needs to know where to look it up.

The [declaration check](nix/checks/validation/check.py) enforces this
for every release. Restrict keywords only at schema positions. Preserve
user-defined property names and data in defaults and examples.

## Versions

The documentation and standalone CLI default to the newest supported
package in Nix version order. The NixOS module follows the package
configured for the service.

The module selects an exact package version when available. Otherwise
it uses the nearest older schema in Nix version order and warns by default.
`apinix.warnOnVersionFallback` controls only that warning. Never select
a newer schema or infer compatibility from version numbers.
Select the API version and validate settings within that schema.

Each service inherits `strictVersions` and `warnOnVersionFallback` from
`apinix` and can override either independently. CI forces strict matching
on each service for integration tests, historical releases, channel checks
and documentation examples.
Discovery and schema generation always use exact versions.

A routine release should require
only a pin, a capture and a translated schema. Maintainers use Multiverse
to find packages. Consumers supply their own packages.

Use the available read and write operations to decide which resources a
release supports. Resolve contract differences during enrichment.
Keep dependency fixes in the affected family and scope them to the
dependency version.

## When validation runs

Reject invalid declarations during Nix evaluation whenever the generated
schema and declaration provide enough information. Evaluation must work
offline, without building a validator or using import from derivation.
Check constraints across fields and lists after merging module definitions
and removing unmanaged nulls. Empty strings, zero and false remain explicit.

Keep runtime validation independent. Preview and apply both validate the
manifest against the translated settings model before reconciliation. An explicit version probe may run first.
Defer checks that need live state or credential contents. For example, a
partial update may omit the initial password of an existing user.

Resolve static choices from the selected field in the release schema.
For `selectOptions`, a unique name stands for its numeric value, including
inside lists. For a scalar with `namedIds`, a name selects a single numeric
ID or string code. For an object with `namedIds`, a name or partial pair selects
the complete `id` and `name`. Reject conflicting pairs. These choices need
no server lookup and create no resource dependencies.

For a numeric field with `namedFlags`, accept the original number or a
list of distinct names. Nix and the manifest loader combine their values
with bitwise OR. An empty list sets zero. Omission leaves the field
unmanaged. The service interprets the resulting mask.

A settings field with `reference` accepts a collection entry name or its
numeric ID. Resolve names during planning. If the declaration creates the
entry, preview the change and wait for its ID before writing the section.

A **dynamic choice** selects a value from a live inventory. The field's
`dynamicChoices.source` names a lookup supplied by the family. When
`dynamicChoices.field` names a companion ID field, retain the name and
supply the ID only if omitted. An array selector accepts names and IDs
in order, including a single selection. Resolve names exactly and reject
missing or ambiguous matches before writing. Explicit IDs need no lookup.

For a string field with `dynamicChoices.many`, accept the original string
unchanged or a list of names and IDs. Only lists go through the resolver.
The family handler encodes the resolved IDs for the service.

Read each inventory once per entry during planning. Keep the resolved
values for apply and verification, and fetch fresh choices on the next
run. The selected entries must already exist. Dynamic choices do not
schedule creation on another server.

During planning, a handler can use `Catalog.settings` to read a dependency
by entry key or numeric identifier. The saved row and planned declaration
stay separate so handlers can check changes to the destination before
using saved credentials. A new entry has no saved row yet.

Planning reads live state to resolve references and determine which
resources need creation. Creation requirements apply only to new entries.
Preview stops after planning. Apply skips unchanged values, preserves
unmanaged fields and requires explicit intent for removal. Verify managed
fields by reading them back. Report ignored writes instead of hiding drift
or trying to reproduce every server-side validation rule.

## Coverage

Cover all declaratively manageable configuration and provisioning for
every supported release. Review mounted routes and writable fields,
including user settings, deletion and operations whose HTTP method hides
a state change. Publishing a route alone does not make it manageable.

Make CI flag unreviewed operations. Link equivalent routes to their options,
explain exclusions such as playback history or one-time scans, and track
missing support separately. Exercise each managed area against the packaged
server. Check that a second apply makes no changes and that correcting
drift preserves undeclared state. Use a NixOS container unless the test
needs its own kernel.

See the [integration guide](services/README.md) for implementation steps
and [maintenance guide](MAINTAINING.md) for release procedures.
