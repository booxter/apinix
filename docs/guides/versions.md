# Choose an API version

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

If Nix reports a missing schema, Apinix doesn't have an option list for
your installed package. Update Apinix and your nixpkgs input together.
Changing `apiVersion` alone won't fix a package mismatch.
