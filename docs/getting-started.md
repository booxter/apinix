# Get started on NixOS

For Docker, Python or Nix, see [Run the standalone CLI](standalone.md).

Start with one application that's already running on NixOS. You'll need
its API key and a NixOS configuration that uses flakes.

## 1. Import Apinix

Add this input to your `flake.nix`:

```nix
inputs.apinix.url = "github:booxter/apinix";
```

Add `apinix` to the arguments of `outputs`. In the `modules` list for
your machine, include `apinix.nixosModules.default` alongside your
existing configuration.

```nix
modules = [
  ./configuration.nix
  apinix.nixosModules.default
];
```

## 2. Choose a service

Open a [service example](index.md#find-a-setting). Save it as a Nix file
next to `configuration.nix` and add its path to the same `modules` list.
If you use Git, add the new file to Git before rebuilding.

Set `apiKeyFile` to the path of a file containing the application's API
key. Use your usual secret manager to put it there before the service
starts. [Keep the key out of your Nix files](guides/secrets.md).

## 3. Check the result

Rebuild and switch to your configuration as usual. Apinix applies your
settings when its service starts. For Radarr, check the result with:

```sh
sudo systemctl status apinix-radarr.service
sudo apinix-radarr-preview
```

A successful preview prints `No changes`. For another application, replace
`radarr` in both commands with its lowercase name. See [Preview and apply](guides/changes.md) if the result surprises you.
