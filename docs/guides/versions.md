# Choose a package and API

Apinix reads the version of the package selected by your NixOS service.
By default this comes from your nixpkgs. To use a different build, set
the service's package in the same module that enables it. Apinix uses
its own pinned nixpkgs to build the configuration tool.

```nix
{ pkgs, ... }:
{
  services.radarr.package = pkgs.radarr;
}
```

Replace `pkgs.radarr` with your package. The **Package** menu on the
options and API pages lists supported versions. Choose the version you
run to see its settings.

## Numbered APIs

Only services with numbered APIs have an `apiVersion` option.
Usually you can leave `apiVersion` out. Apinix selects the highest
version covered by its NixOS tests. The [service pages](../index.md#find-a-setting)
show the default and link to each version's options.

To keep using Sonarr's v3 API, set:

```nix
apinix.sonarr.apiVersion = 3;
```

This changes the options you can use and the requests Apinix sends.
It doesn't change the installed version of Sonarr. A version marked
**Untested** requires an explicit choice and produces a warning.

## If your package doesn't match

Apinix needs an exact match. If your package is missing, update Apinix
or select one of the versions listed in the error. Changing `apiVersion`
alone won't fix a package mismatch.
