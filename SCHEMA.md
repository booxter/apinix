# Schema reference for contributors

When changing a field, first identify which document describes it.

| Document | Question it answers | Consumers |
| --- | --- | --- |
| Discovered OpenAPI | What does this release expose over HTTP? | API clients and Apinix translation |
| Settings model | What can Apinix manage, and how? | NixOS module, CLI, reconciler and reference generators |
| Declaration JSON Schema | What input can an editor validate? | Editors and the CLI's offline validation checks |

See [Adding a service](services/README.md) for the integration steps and
[Updating and testing](MAINTAINING.md#updating-and-testing) for regeneration.

## Discovered OpenAPI

Prefer standard keywords. Describe variants with `oneOf` and distinct
property values. Put examples on the corresponding response or field.
Preserve upstream extensions at their original locations with their names
and values intact.

| Extension | Why it exists | Consumer |
| --- | --- | --- |
| `x-apinix-release` | Upstream `info.version` need not identify the package or numbered API. | Clients match a downloaded document to its service, package version and API version (`null` for unnumbered APIs). |
| `x-apinix-availability` | OpenAPI has no standard relation to an index of other captured releases. | Clients can follow `url` to the service's public availability index. |
| `x-apinix-source` | OpenAPI has no structured provenance field for the route, declaration or registry behind a model. | Reviewers trace definitions and enrichment checks for conflicting sources. |
| `x-apinix-named-ids` | OpenAPI 3.0 lists enum values without their names. | Request translation preserves the mapping as `namedIds`. |
| `x-apinix-named-flags` | OpenAPI cannot describe combinations of bits in a numeric mask. | Request translation preserves the mapping as `namedFlags`. |

For a new extension, record the upstream fact, the limitation of standard
OpenAPI and the consumer here. Register it in the
[artifact check](python/tests/test_artifacts.py).

## Service availability

Each service has one `api/<service>/availability.json` covering its documented
releases. The `service` names the application. The `releases` object maps
stable identities to `packageVersion` (string), `apiVersion` (integer or
`null`) and `upstream` (whether the original OpenAPI document is available).
An identity is the package version followed by `/v<number>` for a numbered
API. Use the registry values for version queries. Ordering has no meaning.
The latest URL is an alias and contributes no additional identity.

Availability lists contain these identities, including when a member occurs
in every release. A missing member is unknown across the indexed documents.
A release without an upstream document provides no evidence of absence.
Membership describes the captured releases only and implies no version range.

`operations` covers the discovered API. `upstreamOperations` covers the
original documents and is omitted when none exist. Keys combine the uppercase
HTTP method, a space and the path. The selected API prefix becomes the literal
`/api/v…` so clients can match an operation across numbered APIs. Other
prefixes stay unchanged.

Services with configuration support also publish `options` (NixOS) and
`declarations` (CLI). Keys identify reference groups and fields, with
`setup` for module options and `[Implementation]` after a resource name
for implementation-specific fields. They are reference keys, so entry
names are implicit. Each release's `fields.json` maps the same keys to
their types, defaults or constraints. A NixOS default is Nix text, with
JSON `null` indicating a required option. CLI `onCreate` constraints apply
only when creating an entry.

## Settings model

The files under `services/<family>/schemas/` use the
[shared vocabulary](GLOSSARY.md). The [model types](python/core/src/apinix_core/model.py)
describe sections and collections. The [contract types](python/core/src/apinix_core/contract.py)
describe operations and field layouts. The `x-apinix-` prefix belongs only
in OpenAPI.

Classify new field keywords in the [artifact check](python/tests/test_artifacts.py).
Document shared semantics here when contributors need to coordinate changes
across consumers. Keep service-specific behavior with its integration.

### Choosing a value

The source of the names determines when a declaration can be resolved.

| Field metadata | Source | Resolution |
| --- | --- | --- |
| `selectOptions` | Choices published by the release | Match a unique name to its value, including inside lists. |
| `namedIds` | Release mapping | A scalar name selects a numeric ID or string code, including in array items. With `allowOtherIds`, accept any integer within the field's bounds. For an object, a name or partial pair selects a complete `id` and `name`. Reject conflicting pairs. |
| `namedFlags` | Release mapping | Accept the numeric mask or combine distinct flag names with bitwise OR. An empty list sets zero. |
| `reference` | Local collection | Accept an entry name or numeric ID. A name can refer to an entry created by the same declaration. |
| `dynamicChoices` | Live inventory supplied by a family | Match exact names to existing choices during planning. Explicit IDs need no lookup. |

The first three resolve offline and introduce no dependencies. For a local
reference, preview can report a change before the service assigns an ID.
Wait for creation before writing a dependent section or entry. A collection
can also define `references` to map aliases such as `tagNames` to API fields.

`requiresEnabled` maps a field to a collection whose named entry must be
declared and cannot have `enabled = false`. Plan the dependency first so the
handler can check its live state.

For a collection with `rankField`, give explicitly ranked entries consecutive
ranks starting at one. Unranked entries retain their relative order.

### Live choices

`dynamicChoices.source` selects a family lookup. Read each needed inventory
once per entry during planning. Reuse the resolved values for apply and
verification, then fetch fresh choices on the next run. Reject missing or
ambiguous names before writing. A lookup cannot create an entry on another
server.

- With `dynamicChoices.field`, retain the companion name field and supply
  the target ID only when omitted.
- An array selector accepts a single selection or an ordered list of names
  and IDs.
- With `dynamicChoices.many` on a string field, pass a wire string through
  unchanged. Resolve lists of names and IDs and let the family encode them.

See the [choice resolver](python/runtime/src/apinix/choices.py) and
[collection catalog](python/runtime/src/apinix/collections.py). A handler
can use `Catalog.settings` to compare the saved destination with the planned
one before reusing credentials. A new entry has no saved row.

### Private inputs

The [secrets guide](docs/guides/secrets.md) describes file formats and
defaults. Validate file declarations and reject overlapping sources offline.
At runtime, load each complete `settingsFiles` field and each complete
`resourceFiles` collection before resolving references or planning removals.

For embedded credentials, remove the `File` suffix from keys marked
`secretFor` and restore it for creation checks and handlers. Reject nested
credential paths in private files. For implementation fields, consult both
the selected schema and live template metadata. A plugin or partial update
may reveal a sensitive field only during planning.

## Declaration JSON Schema

The CLI and website publish the same Draft 7 schema. Translate supported
constraints and annotations, including `example` to `examples`. Omit runtime
instructions and discovery metadata. For instance, an editor can require a
nonempty tag label. Only the reconciler can check the live tag inventory.

The [declaration check](nix/checks/validation/check.py) restricts keywords
at schema positions while preserving property names and data inside defaults
and examples. Run the [shared cases](CONTRIBUTING.md#check-declaration-validation)
to compare the editor, CLI and NixOS module.
