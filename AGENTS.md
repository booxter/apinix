# Working on Apinix

- Prefer upstream schemas. Derive fields and types once for Nix and the
  runtime. Document any unavoidable application-specific exceptions.
- Add shared abstractions when a second integration demonstrates the need.
- Preserve undeclared settings and avoid writes when the server agrees.
- Keep credentials out of the Nix store, command lines and logs.
- Test behavior against the packaged service in a NixOS container.
  Use a VM only if the test needs its own kernel.
- Use Nix for development tools. Run `nix fmt` and `nix flake check`.
  On Darwin, also build the relevant Linux checks on a configured builder.
- Make focused local commits. Do not push or deploy without permission.
