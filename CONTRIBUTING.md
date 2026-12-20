# Contributing

Use `nix develop` for local tooling. Run `nix fmt` and `nix flake check`
before submitting a change.

Start with a small, independently testable resource. Prefer a versioned
upstream API specification. If the specification is incomplete, seek an
upstream fix and explain why any local workaround is necessary.

Include a NixOS test that applies the declaration to the real service,
checks convergence and corrects drift without changing unmanaged fields.
