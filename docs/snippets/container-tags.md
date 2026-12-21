**Container tags**

The image targets Linux amd64. For automation, pin a
[release](https://github.com/booxter/apinix/releases) such as
`ghcr.io/booxter/apinix:0.1.1`. Omit the leading `v` from the Git tag.

To follow stable releases, replace `0.1.1` with `latest` in the example.
Prereleases only get their version tag. Pull the image to update.

```sh
docker pull ghcr.io/booxter/apinix:latest
```
