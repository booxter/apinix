# Contributing

Use `nix develop` for local tooling. Run `nix fmt` and `nix flake check`
before submitting a change.

Run `nix run .#update-schemas` from the checkout root after updating
nixpkgs. Review the generated diff. On Darwin, run the Servarr tests
with a Linux builder using
`nix build --no-link .#checks.x86_64-linux.{lidarr,prowlarr,radarr,sonarr}`.

Start with a small, independently testable resource. Prefer a versioned
upstream API specification. Let the server validate declarations and use
read-back to detect ignored changes. Reserve local workarounds for issues
that prevent safe reconciliation, and document why they are necessary.

Include a NixOS test that applies the declaration to the real service,
checks convergence and corrects drift without changing unmanaged fields.
