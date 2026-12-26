# Apinix glossary

Use these terms consistently in Nix, Python and documentation. Preserve
upstream names and public configuration keys even when they use different
terminology.

## Services and releases

A **service** is an application Apinix can configure. A **family** groups
services that share an integration. Radarr and Sonarr are two services in
the Servarr family.

A **release** is a packaged version of a service. An **API version** selects
an interface within a release. One Sonarr release can expose both v3 and v5.

A **capture** records evidence from a specific release, such as the original
OpenAPI document or a response listing available templates. The **discovered
API** is the OpenAPI document built from that evidence.

## Declarations

The **settings model** is the internal schema describing what Apinix can
manage for a release and API. A **declaration** contains the choices a user
wants Apinix to enforce. The **declaration JSON Schema** describes the
accepted input for editors. See the [schema reference](SCHEMA.md).

### Radarr example

```nix
services.radarr.apinix = {
  settings.ui.showRelativeDates = false;
  resources.notification.local = {
    implementation = "Webhook";
    onGrab = true;
    fields.url = "https://example.org/events";
    secretFiles.password = "/run/secrets/webhook";
  };
};
```

| Term | Meaning in this example |
| --- | --- |
| Section | `ui` groups settings that belong to a single object. |
| Resource | `notification` is a collection of entries. |
| Entry | `local` is one notification in that collection. |
| Identity | Radarr's notification name matches the declared entry to a saved one. Other resources may use several fields together. |
| Identifier | Radarr assigns the saved notification an ID that Apinix can use in requests. |
| Implementation | `Webhook` selects the kind of notification and its available fields. |
| Template | The server supplies defaults for creating a notification. Several templates can share an implementation. |
| Field | `url` is a public value. The declaration gives a file path for the private `password` value. |

## Runtime

**Provisioning** initializes a fresh server. **Reconciliation** compares a
declaration with the running service and brings managed values into agreement.
**Drift** is a difference between the two. A **plan** records the changes
needed to correct it. Preview reports the plan and apply carries it out.

A **handler** implements behavior for a kind of resource. **Provider** has
the meaning the service gives it. Servarr calls integrations like Webhook
providers, while Audiobookshelf has metadata providers.

A **rank** places an entry at a specific position in an ordered collection.
A **private collection** protects the names and contents of every entry,
including URLs and references.
