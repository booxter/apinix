# Working on Apinix

- Treat upstream schemas and live metadata as authoritative. Derive fields,
  types and constraints once for Nix and reconciliation. When a contract is
  incomplete, enrich a separate discovered OpenAPI from packaged evidence.
  Record the source and leave a TODO(upstream) beside each workaround with
  the upstream change that would let us remove it. Follow up separately.
  Never guess from names or sample values,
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
- A routine release should only add its pin, capture and translated schema.
  Use the actual read and write operations for optional resources. When the
  architecture changes, select a named implementation once during discovery
  and reuse it for translation, documentation and NixOS fixtures.
- Keep dependency fixes in the affected family, scoped to the dependency
  version. Limit broken upstream test exceptions to individual release
  builds. Always run Apinix's tests against the packaged server.
- Before retiring a release, run `nix run .#list-compatibility`. Remove
  unused selectors, implementations, fixes, fixtures and route exclusions
  together with the last release that requires them.
- Add shared abstractions when a second integration demonstrates the need.
- Preserve undeclared settings and avoid writes when the server agrees.
- Keep credentials out of the Nix store, command lines and logs.
- Test behavior against the packaged service in a NixOS container.
  Use a VM only if the test needs its own kernel.
- Use Nix for development tools. Run `nix fmt` and `nix flake check`.
  On Darwin, also build the relevant Linux checks on a configured builder.
- Make focused local commits. Do not push or deploy without permission.
