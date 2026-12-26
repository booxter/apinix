# Working on Apinix

- Read [the architecture and principles](ARCHITECTURE.md) before changing
  code. Follow the [integration guide](services/README.md) for service work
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
