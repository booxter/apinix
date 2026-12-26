# Run Apinix from the command line

Apinix runs once each time you call it. Start with a running service and
its API key. The CLI reads YAML or JSON files. The examples below use Radarr.

## Choose how to run Apinix

=== "Docker"

    With Radarr running in a container named `radarr`, use a private
    directory for your configuration and key. Run these commands there.
    The shell function shares Radarr's network so you can use loopback.

    ```sh
    apinix() {
      docker run --rm --network container:radarr \
        -v "$PWD:/config:ro" -w /config \
        -v apinix-state:/state \
        ghcr.io/booxter/apinix:0.1.1 "$@"
    }
    apinix list-services
    ```

    The image runs as UID 10001. Give that user read access to the
    directory and files. The named volume keeps state between runs.

    --8<-- "snippets/container-tags.md"

=== "Docker Compose"

    Add this service and volume to the Compose project that runs
    `radarr`. Put your configuration and key in an `apinix` directory
    beside the Compose file. Make both readable by UID 10001.

    ```yaml
    services:
      apinix:
        image: ghcr.io/booxter/apinix:0.1.1
        profiles: [tools]
        network_mode: service:radarr
        working_dir: /config
        volumes:
          - ./apinix:/config:ro
          - apinix-state:/state
    volumes:
      apinix-state:
    ```

    Run these commands from the project directory.

    ```sh
    mkdir -p apinix
    apinix() {
      docker compose run --rm apinix "$@"
    }
    apinix list-services
    ```

    --8<-- "snippets/container-tags.md"

=== "Python"

    Use Python 3.13 or newer and the GitHub CLI. Start with an empty
    `wheels` directory so all packages come from the same release.

    ```sh
    gh release download v0.1.1 --repo booxter/apinix --pattern '*.whl' --dir wheels
    python3 -m venv .venv
    . .venv/bin/activate
    python -m pip install wheels/*.whl
    apinix list-services
    ```

    Without the GitHub CLI, download all the wheels from one
    [release](https://github.com/booxter/apinix/releases) into `wheels`
    and start at the second command.

=== "Nix"

    With flakes enabled, run the CLI directly.

    ```sh
    nix run github:booxter/apinix#apinix -- list-services
    ```

    For the commands below, open a shell with Apinix on your path.

    ```sh
    nix shell github:booxter/apinix#apinix
    ```

    To apply settings at boot, use the [NixOS module](getting-started.md).

## Try Radarr

Save this as `radarr.yaml` (under `apinix/` for Compose).
It shows dates instead of “yesterday”.

```yaml
settings:
  ui:
    showRelativeDates: false
```

Check the file offline. For another service, choose **CLI config** on its
[service page](index.md#find-a-setting) to download a working example
and the JSON Schema for your editor.

```sh
apinix validate radarr --config radarr.yaml
apinix schema radarr > radarr.schema.json
```

Run `validate` even if your editor accepts the file. It also checks for
duplicate entry identities, gaps in ranks, references to entries marked
for removal and conflicting sources for plugin fields. Preview resolves
names against the server and checks requirements for creating new entries.

Save the API key in a private file called `radarr.key` beside the YAML file.
Preview the changes, then apply them when you're ready.

```sh
apinix preview radarr --config radarr.yaml --url http://127.0.0.1:7878 --api-key-file radarr.key
apinix apply radarr --config radarr.yaml --url http://127.0.0.1:7878 --api-key-file radarr.key
```

Run preview again. You should see `No changes`. Apinix leaves other
settings alone. Use HTTPS for remote servers. Plain HTTP works on loopback.
Include `/api` in the URL for Aurral and `/api/v1` for Seerr.
For other services use the server base URL.

## Private settings

Use `settingsFiles` to load individual fields at runtime. For example, in
Audiobookshelf you can keep the SMTP host inline and the addresses private.

```yaml
settings:
  email:
    host: smtp.example.org
    passFile: /run/secrets/smtp-password
settingsFiles:
  email:
    user: /run/secrets/smtp-user
    ereaderDevices: {path: /run/secrets/readers, format: json}
```

`validate` checks paths and rejects duplicate declarations without reading
the files. Run `preview` to check [private settings](guides/secrets.md#private-settings)
against the service schema.

## Private collections

Use an absolute path visible to Apinix. Leave the same collection out of
`resources`.

```yaml
resourceFiles:
  indexer: /run/secrets/indexers
```

See [private collections](guides/secrets.md#private-collections) for the
file contents. YAML is the default. To require JSON, use
`indexer: {path: /run/secrets/indexers, format: json}`.
`validate` skips private contents. Run `preview` to check them.

## Choose the server version

`apinix list-versions radarr` shows the default package and API.
Use `--package-version` and `--api-version` to select another release.
On Jellyfin and Servarr, `--detect-version` asks the server for its
version during preview or apply.

If the exact package is missing, Apinix warns and uses the nearest older
schema. Pass `--strict` to reject that fallback or `--quiet-fallback` to
silence its warning. Without an explicit version or detection, Apinix uses
the newest server version it supports.

## Automation

Use `preview --check` to exit with code 3 when changes are pending.
A successful run returns 0. Errors return 1 and usage errors return 2.
Add `--json` for machine-readable output.

Keep a private, writable `--state-dir` for each instance. By default Apinix
chooses one under `$XDG_STATE_HOME/apinix` or `~/.local/state/apinix`.
Keep it between runs so Apinix can recognize unchanged secrets that the
server hides. If Apinix reports a required restart, restart the service
and remove the `restart-required` file in that directory.

## First-time setup

Keep the setup wizard private until provisioning finishes. You can run
Apinix on another machine over HTTPS or use HTTP on loopback. Give it
a private password file and a writable state directory for this instance.
Apinix only needs API access to the application.

```sh
apinix provision jellyfin --url http://127.0.0.1:8096 --administrator owner --password-file owner.password --state-dir ./jellyfin-state
```

Use `--api-key-file ./jellyfin-state/api-key` for later runs. For an
existing server, supply its API key directly to preview or apply.

Use the same arguments for the other services, with the appropriate API
base URL and a separate state directory.

| Service | Example `--url` | Additional arguments |
| --- | --- | --- |
| `audiobookshelf` | `https://books.example.org` | None |
| `aurral` | `https://music.example.org/api` | None |
| `seerr` | `https://requests.example.org/api/v1` | `--jellyfin-url https://media.example.org` |

For Seerr, supply the existing Jellyfin administrator's credentials.
Seerr must be able to reach the Jellyfin URL.

### If setup stops

Provisioning is a one-time operation. If the server is still fresh, fix
the error and run the command again. If an administrator already exists,
finish the wizard manually and obtain an API key from the service. Pass
the key file to `preview` and `apply` with `--api-key-file`. Apinix refuses
to overwrite an existing saved key.

Audiobookshelf only shows a key when it issues it. If you lost that key,
revoke it and create a replacement.

When upgrading, remove `--database` and `--server-config` from commands.
