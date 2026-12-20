# Contributing

Use `nix develop` for local tooling. Run `nix fmt` and `nix flake check`
before submitting a change.

Register each service family in [services/default.nix](services/default.nix).
Keep its NixOS module, schema builds and integration tests together under
`services/<family>/`. Put API discovery and conventions in
`schema/src/apinix_schema/<family>/`, and authentication and resource
transformations in `runtime/src/apinix/<family>/`. Use synthetic examples
to test shared code without depending on a particular service.

Run `nix run .#update-schemas` from the checkout root after updating
nixpkgs. Review the generated diff, including removed versions. The updater
replaces generated schemas for each application with the versions bundled
in its pinned package.

Each API gets a NixOS check named `<application>-v<version>`. On Darwin,
use a Linux builder, for example
`nix build --no-link .#checks.x86_64-linux.sonarr-v5`.
If an API cannot be tested, list its number in the application's
`untested` list in [applications.nix](services/servarr/applications.nix)
and document why.

Start with a small, independently testable resource. Prefer a versioned
upstream API specification. Let the server validate declarations and use
read-back to detect ignored changes. Reserve local workarounds for issues
that prevent safe reconciliation, and document why they are necessary.

Include a NixOS test that applies the declaration to the real service,
checks convergence and corrects drift without changing unmanaged fields.
