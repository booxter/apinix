# How Apinix works

Suppose you want Sonarr to keep shows that disappear from an import list
and mark them with an `archived` tag. You want the same configuration to
work on a new server and on one you've used for years.

```nix
services.sonarr.apinix = {
  resources.tag.archived = { };
  settings.importlist = {
    listSyncLevel = "keepAndTag";
    listSyncTag = "archived";
  };
};
```

On the existing server, someone may already have created the tag. On the
new server, Sonarr will assign it an ID only after creation. The declaration
works in both places because it describes the relationship by name and
leaves the sequence of API calls to Apinix.

**Users choose which values Apinix manages.** The service owns its
configuration and database. Apinix makes changes through the service's API,
so the service can enforce its own rules and users can keep editing other
settings in the application. The same declaration can also be written in
YAML or JSON and applied without Nix.

## What can we know before connecting?

We can learn which settings a release supports by examining a clean copy
of the packaged service. We can only learn whether `archived` already
exists by asking the user's server. Keeping those two kinds of knowledge
separate lets people check a configuration before the server even exists.

```text
Building support for a release

  Packaged service
        │ capture
        ▼
  Release evidence ── enrich ──► Discovered OpenAPI
                                         │ translate
                                         ▼
                                  Settings model
                                   │           │
Configuring an instance            ▼           ▼
  Nix declaration ───────────► NixOS module   CLI ◄── YAML or JSON
                                   │           │
                                   └─────┬─────┘
                                         ▼
                                    Reconciler ◄──► Service API
```

**Capture** preserves the original evidence so we can check our
interpretation later. An API document might say that a notification
accepts a list of fields, while the server's templates tell us which
fields a webhook actually accepts.

**Enrichment** brings those facts together into a public OpenAPI document.
This is the one place that combines the original API with supplementary
captures. Another API client should be able to use the result independently.

**Translation** takes that same document and builds a settings model
offline. It describes the choices Apinix offers and how to read and write
them. Seeing a field in a response tells us we can read it. We still need
to establish whether the service accepts and retains changes to it.

## One model, two ways to declare intent

The NixOS module and standalone CLI use the same release model. From it we
also generate editor schemas and configuration references. Adding a setting
in one place should make it available to both kinds of user, with the same
meaning and constraints.

The frontends have different information available to them. Nix can check
a declaration after merging several modules. An editor can check the shape
of a single file. Neither can know which tags exist on a running Sonarr
instance. Enforce each rule as early as the available evidence allows, and
validate again at runtime so every path to a write is covered.

Nix evaluation must work offline, without building a validator or using
import from derivation.
The standalone CLI ships the models it needs. Both paths lead to the same
reconciler, so previewing and applying a declaration have the same semantics
regardless of where it came from.

## What a run may change

**Omission leaves a value unmanaged.** In the example, the empty tag entry
asks Apinix to ensure that the tag exists. Removing that line gives up
ownership of the tag. Deleting a saved entry requires explicit intent and
support from the integration. An explicitly supplied empty list, zero or
`false` is still a choice.

The reconciler reads the current state and builds a plan before writing.
If the declaration only refers to `archived`, the label must identify one
existing tag. A missing or ambiguous label stops the plan. If the declaration
also asks Apinix to create the tag, preview can explain both changes even
though the ID is still unknown.

Apply follows those dependencies. It creates the tag if needed, reads the
assigned ID and uses it when updating the import list settings. If Sonarr
requires the whole settings object, Apinix preserves the values the user
left unmanaged. It reads back the result because a successful HTTP response
can still hide an ignored field.

When a declaration explicitly identifies an external provider, an
integration can defer the missing entry and writes that depend on it.
Report what they are waiting for and check again on the next run. A
write that replaces a whole list must wait for all its references.

**Once the server matches the declaration, applying it again should make
no writes.** This also helps with recovery. Sonarr may accept the new tag
and then reject the settings update. There is no transaction across those
requests. The next run must recognize the existing tag and plan only the
work left.

First-time provisioning has a narrower purpose. It establishes access to a
fresh server through the service's setup API. Once the service is initialized,
recovery must preserve that identity and any saved credentials. Ordinary
reconciliation can then take over.

## What stays private

A configuration can pass through source control, the Nix store, build
caches and logs before it reaches a server. Treat everything on that path
as public, including file paths. Keep private values in runtime files and
out of captures, generated artifacts, command arguments, environment
variables and diagnostics.

Privacy extends beyond passwords. A collection name, URL or reference can
reveal which services a person uses. When a collection is private, reports
and errors must protect its entries even when another resource refers to
them. Preview has the same obligation as apply.

The service decides what it returns on readback. A visible credential is
still sensitive, and a masked one gives us little evidence about its value.
Preserve credentials during unrelated changes and keep any state needed to
recognize successful rotations private.

## Where should a change live?

Start with the reason for the change. The same field can involve decisions
at several layers.

- **Would another API client need this fact?** Put it in the discovered
  API. For example, a password required by the server when creating an
  account belongs in the creation request schema.
- **Is it a choice about how Apinix manages this service?** Keep it in the
  service family. An integration may require a password to avoid sending
  an invitation even when the server permits either behavior.
- **Do several integrations need the same behavior?** Put the common part
  in the engine. Sonarr knows which setting selects a tag. The engine knows
  how to wait for a new entry's ID and preserve unrelated settings.

Use the shared engine for ordinary operations. Keep exceptions near the
service that needs them until a second integration makes the common rule
clear. Each family should be usable without installing unrelated families.

## What counts as support?

Support is a claim about a packaged release and its API. Different releases
can expose different operations, and one release can offer several APIs.
Select the package first, then the API within it. Prefer an exact match.
An older schema can be a useful fallback, but a version number alone cannot
establish compatibility. Discovery and release tests use exact versions.

Aim to cover every setting and provisioning operation that can be managed
declaratively. Review newly discovered operations, explain exclusions and
track gaps. A published route tells us where to investigate. Evidence that
a feature works comes from exercising the packaged service.

For the Sonarr example, that means trying an existing tag, a new tag and a
missing label. Check that preview leaves the server untouched, apply changes
only the intended values, and another apply has nothing left to do. Then
change a managed value in the application and confirm that Apinix corrects
the drift while preserving unrelated edits. These are the same questions
to ask of any integration.

## Further reading

- [Glossary](GLOSSARY.md) and [schema reference](SCHEMA.md) for shared terms and contracts
- [Adding a service](services/README.md) for integration steps and examples
- [Contributing](CONTRIBUTING.md) for validation and testing
- [Maintaining Apinix](MAINTAINING.md) for releases, regeneration and documentation
