# Use Apinix without Nix

Start with a running service and its API key. Apinix runs once each time
you call it. You choose when to apply changes.

## Install

With Python 3.13 or newer, download the wheels from one
[release](https://github.com/booxter/apinix/releases) into an empty
`wheels` directory. Install them in a virtual environment.

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install wheels/*.whl
apinix list-services
```

You can also [run the container](#docker-compose).

## Try Radarr

Save this as `radarr.yaml`. It shows dates instead of “yesterday”.

```yaml
settings:
  ui:
    showRelativeDates: false
```

Check the file offline. For another service, choose **YAML / JSON** on its
[service page](index.md#find-a-setting) to download a working example
and the JSON Schema for your editor.

```sh
apinix validate radarr --config radarr.yaml
apinix schema radarr > radarr.schema.json
```

Save the API key in a private file called `radarr.key`. Preview the
changes, then apply them when you're ready.

```sh
apinix preview radarr --config radarr.yaml --url http://127.0.0.1:7878 --api-key-file radarr.key
apinix apply radarr --config radarr.yaml --url http://127.0.0.1:7878 --api-key-file radarr.key
```

Run preview again. You should see `No changes`. Apinix leaves other
settings alone. Use HTTPS for remote servers. Plain HTTP works on loopback.
Include `/api` in the URL for Aurral and `/api/v1` for Seerr.
For other services use the server base URL.

## Choose a version

`apinix list-versions radarr` shows the default package and API.
Use `--package-version` and `--api-version` to select another release.
On Jellyfin and Servarr, `--detect-version` asks the server for its
version during preview or apply.

If the exact package is missing, Apinix warns and uses the nearest older
schema. Pass `--strict` to reject that fallback or `--quiet-fallback` to
silence its warning. Without an explicit version or detection, Apinix uses
the bundled default.

## Automation

Use `preview --check` to exit with code 3 when changes are pending.
A successful run returns 0. Errors return 1 and usage errors return 2.
Add `--json` for machine-readable output.

Keep a private, writable `--state-dir` for each instance. By default Apinix
chooses one under `$XDG_STATE_HOME/apinix` or `~/.local/state/apinix`.
Keep it between runs so Apinix can recognize unchanged secrets that the
server hides. If Apinix reports a required restart, restart the service
and remove the `restart-required` file in that directory.

## Docker Compose

Add this service to a Compose project with a running service named
`radarr`. Sharing its network lets Apinix reach Radarr on loopback.
Make the key readable by UID 10001. Set `APINIX_VERSION` to a released
version without the leading `v`.

```yaml
services:
  apinix:
    image: ghcr.io/booxter/apinix:${APINIX_VERSION}
    network_mode: service:radarr
    volumes:
      - ./radarr.yaml:/config.yaml:ro
      - ./radarr.key:/run/secrets/key:ro
      - apinix-state:/state
volumes:
  apinix-state:
```

```sh
docker compose run --rm apinix preview radarr --config /config.yaml --url http://127.0.0.1:7878 --api-key-file /run/secrets/key
```

Replace `preview` with `apply` to save the changes.

## First-time setup

For a fresh server, keep the setup wizard private until setup finishes.
Supply the administrator password in a private file.

```sh
apinix provision jellyfin --url http://127.0.0.1:8096 --administrator owner --password-file owner.password --state-dir ./jellyfin-state
```

Use `--api-key-file ./jellyfin-state/api-key` for later runs. If setup
stops early, retry with the same state directory and server.

Aurral and Audiobookshelf also require `--database` pointing to the
server's SQLite file. Seerr requires its local `settings.json` via
`--server-config` and a `--jellyfin-url`. Use the existing Jellyfin
administrator's credentials. For an initialized server supply its API key
directly to preview or apply.
