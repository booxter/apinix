# Choose an API version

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

Apinix needs an option list for the exact application release you're
running. If Nix reports a missing schema, compare your service package
version with the one on its service page. Use a matching package or
update Apinix and your nixpkgs input together.
