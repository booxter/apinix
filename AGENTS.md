# Working on Apinix

- Read [ARCHITECTURE.md](ARCHITECTURE.md) in full before making changes,
  even when continuing an earlier task. Treat its principles as requirements
  for code, tests, documentation and examples. Before committing, review the
  actual diff against the relevant sections and correct any violations.
- Follow the [integration guide](services/README.md) for service work
  and the [maintenance guide](MAINTAINING.md) for releases and regeneration.
- Follow the [shared vocabulary](ARCHITECTURE.md#vocabulary) in filenames,
  code, tests and documentation. Use the same terms in Nix and Python.
  Preserve upstream names and public configuration keys. Document new
  shared concepts there when introducing them.
- Use Nix for development tools. Follow [Contributing](CONTRIBUTING.md)
  for validation. Run `nix fmt` and `nix flake check`. On Darwin, also run
  the relevant Linux checks on a configured builder.
- Review captures for secrets and generated settings for option changes.
- Make focused local commits. Do not push or deploy without permission.
- When a commit resolves a GitHub issue, add `Fixes #<number>` on its own
  line in the commit body.
