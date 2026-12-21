# Apinix

Manage application settings from NixOS. Apinix applies your choices
through each application's API at boot and leaves other settings alone.

[Get started](https://booxter.github.io/apinix/getting-started/) ·
[Service examples and NixOS options](https://booxter.github.io/apinix/#find-a-setting) ·
[Explore APIs](https://booxter.github.io/apinix/#explore-apis)

Add `inputs.apinix.url = "github:booxter/apinix";` to your flake and
include `apinix.nixosModules.default` in your NixOS modules. For example,
to show dates instead of “yesterday” in Radarr:

```nix
{
  services.radarr.enable = true;
  apinix.radarr = {
    enable = true;
    apiKeyFile = "/run/secrets/radarr-api-key";
    settings.ui.showRelativeDates = false;
  };
}
```

Point `apiKeyFile` at a file containing Radarr's existing API key.
After rebuilding, run `sudo apinix-radarr-preview` to see what would change.

You can also use the OpenAPI files without enabling a NixOS module.
For example, `nix build .#seerr-openapi` writes Seerr's discovered API to
`result/v1/openapi.json`.

To read the documentation locally, run `nix run .#docs-serve` from this
checkout and open [the local site](http://127.0.0.1:8000/).

See [Contributing](CONTRIBUTING.md) to develop and test a patch.
