# Working on Apinix

- Treat upstream schemas and live metadata as authoritative. Derive fields,
  types and constraints once for Nix and reconciliation. Fix missing or
  incorrect annotations upstream. Never guess from names or sample values,
  hide ignored fields, or duplicate server validation to prevent drift.
- Leave unknown types open. Fail clearly on ambiguous operations. Verify
  writes by reading back the managed fields.
- Keep adapter rules for semantics the API cannot express. Document why
  each exception is necessary and test it against the packaged service.
  Preserve credential safety and unmanaged state when metadata is incomplete.
- Keep `upstream/` and `schemas/` separate. Capture OpenAPI and public
  service metadata with `nix run .#update-upstream`. Keep Apinix policy in
  offline translation (`nix run .#update-schemas`). Use `nix run .#update`
  for a package upgrade. Review and commit both generated trees separately.
- Add shared abstractions when a second integration demonstrates the need.
- Preserve undeclared settings and avoid writes when the server agrees.
- Keep credentials out of the Nix store, command lines and logs.
- Test behavior against the packaged service in a NixOS container.
  Use a VM only if the test needs its own kernel.
- Use Nix for development tools. Run `nix fmt` and `nix flake check`.
  On Darwin, also build the relevant Linux checks on a configured builder.
- Make focused local commits. Do not push or deploy without permission.
