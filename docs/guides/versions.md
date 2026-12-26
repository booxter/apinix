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

Replace `pkgs.radarr` with your package. The documentation opens on the
newest supported release. If you run an older version, choose it in the
**Package** menu to see its settings.

## Numbered APIs

Only services with numbered APIs have an `apiVersion` option.
Usually you can leave `apiVersion` out. Apinix selects the highest
version covered by its NixOS tests. The [service pages](../index.md#find-a-setting)
show the default and link to each version's options.

To keep using Sonarr's v3 API, set:

```nix
services.sonarr.apinix.apiVersion = 3;
```

This changes the options you can use and the requests Apinix sends.
It doesn't change the installed version of Sonarr. A version marked
**Untested** requires an explicit choice and produces a warning.

## Compare versions before upgrading

Open **Compare** from a service with multiple releases or APIs. Set **From**
to the version you run and **To** to the version you plan to use. Choose
**NixOS options** or **CLI config** and filter for removed or changed fields.
Expand a change to see both values. Copy the page URL to share your filters.

For a single setting, select its availability badge in the reference.
The list covers documented versions only.

**Upstream API** compares the published service documents. **Discovered API**
includes what Apinix learned from captures. Both compare operations, parameters
and request and response schemas. A change to a response may leave your
configuration untouched. Matching schemas alone cannot guarantee compatibility.

## If your package doesn't match

If your package version is missing, Apinix warns and uses the closest
older schema. It still checks your settings against that schema, but the
server may have changed. Update Apinix or pin the service to a listed
package version to get an exact match.

To keep using older schemas without the fallback warning, set

```nix
apinix.warnOnVersionFallback = false;
```

Other warnings, including those for untested APIs, still appear.
To require an exact match for every service regardless of warning settings, set

```nix
apinix.strictVersions = true;
```

Evaluation always fails if the package has no version or predates every
available schema. Changing `apiVersion` won't change the package selection.

## Make an exception for one service

Each service inherits both settings. You can override either one.
For example, to require exact matches everywhere except Aurral and
silence its fallback warning, use

```nix
apinix.strictVersions = true;
services.aurral.apinix = {
  strictVersions = false;
  warnOnVersionFallback = false;
};
```
