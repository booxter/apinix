# Apinix

> [!WARNING]
> Apinix is under active development. We may merge breaking changes into
> `main` without prior notice. Pin a release or commit and review changes
> before upgrading.

Manage application settings with the NixOS module or the standalone CLI.
Apinix applies your choices through each application's API and leaves
other settings alone.

[NixOS](https://booxter.github.io/apinix/getting-started/) ·
[Standalone CLI](https://booxter.github.io/apinix/standalone/) ·
[Service examples, schemas and APIs](https://booxter.github.io/apinix/#find-a-setting)

## Standalone

[Choose Docker, Docker Compose, Python or Nix](https://booxter.github.io/apinix/standalone/#choose-how-to-run-apinix).
To try the CLI with Docker, run

```sh
docker run --rm ghcr.io/booxter/apinix:0.1.1 list-services
```

Pin a version for automation. Use `:latest` to try the newest stable
release. Prereleases leave that tag unchanged.

Once you have the `apinix` command, save this as `radarr.yaml` to show
dates instead of “yesterday”.

```yaml
settings:
  ui:
    showRelativeDates: false
```

Save Radarr's API key in a private file called `radarr.key`.

```sh
apinix validate radarr --config radarr.yaml
apinix preview radarr --config radarr.yaml --url http://127.0.0.1:7878 --api-key-file radarr.key
```

Replace `preview` with `apply` to save the changes.

## NixOS

Add `inputs.apinix.url = "github:booxter/apinix";` to your flake and
include `apinix.nixosModules.default` in your NixOS modules. For example,
to show dates instead of “yesterday” in Radarr:

```nix
{
  services.radarr = {
    enable = true;

    apinix = {
      enable = true;
      apiKeyFile = "/run/secrets/radarr-api-key";
      settings.ui.showRelativeDates = false;
    };
  };
}
```

Point `apiKeyFile` at a file containing Radarr's existing API key.
After rebuilding, run `sudo apinix-radarr-preview` to see what would change.

## API reference

You can also use the OpenAPI files without enabling a NixOS module.
For example, `nix build .#seerr-openapi` writes Seerr's discovered API to
`result/v1/openapi.json`.

To read the documentation locally, run `nix run .#docs-serve` from this
checkout and open [the local site](http://127.0.0.1:8000/).

See [Contributing](CONTRIBUTING.md) to develop and test a patch.
