# Keep credentials and collections private

Put the application's API key in a file readable by root. Give Apinix
the absolute path as a **quoted string**.

```nix
services.radarr.apinix.apiKeyFile = "/run/secrets/radarr-api-key";
```

A Nix path literal or an inline password could put the secret in the Nix store.

## Passwords for other services

Use `fields` for public values and `secretFiles` for paths to private
values. Use `secretFiles.apiKey` even if the service displays the key
in plain text.

```nix
--8<-- "examples/servarr/webhook.nix"
```

## Private settings

Use `settingsFiles` for individual fields in a settings section. Keep dedicated
credential options such as `passFile` under `settings`. Declare each field once.

```nix
services.audiobookshelf.apinix = {
  settings.email = {
    host = "smtp.example.org";
    passFile = "/run/secrets/smtp-password";
  };
  settingsFiles.email = {
    user = "/run/secrets/smtp-user";
    fromAddress = "/run/secrets/smtp-from";
    ereaderDevices = { path = "/run/secrets/readers"; format = "json"; };
  };
};
```

Put the whole field value in the file. For example, the readers file contains
a JSON array. Strings default to plain text with trailing line endings removed.
Other fields default to YAML. You can specify `json` or `yaml` for any field.
Inside an object or list, supply credentials directly, as in private collections.
Preview and apply validate the loaded values. Reports show field names only.

## Private collections

To keep names and URLs private too, put the whole collection in one file.
For example, with sops-nix, point Prowlarr at a secret containing your indexers.

```nix
services.prowlarr.apinix.resourceFiles.indexer =
  config.sops.secrets."prowlarr/indexers".path;
```

Put the entries directly in the file. Omit `resources.indexer` from Nix.

```yaml
MyTracker:
  implementation: BeyondHD
  fields:
    apiKey: "your-key"
```

Include credentials directly in the file. Use `password` for `passwordFile`
and `fields.apiKey` for `secretFiles.apiKey`. Choose a path that reveals no secrets.
Apinix reports counts instead of private entry names.

YAML is the default regardless of filename. To require JSON, set
`resourceFiles.indexer = { path = "/run/secrets/indexers"; format = "json"; };`.

## Rotate a credential

Update the file and [run Apinix](changes.md). If the application hides a
saved password, Apinix cannot detect changes made only in the web interface.
