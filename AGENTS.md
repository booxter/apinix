# Working on Apinix

- Read [ARCHITECTURE.md](ARCHITECTURE.md) in full before making changes,
  even when continuing an earlier task. Treat its principles as requirements
  for code, tests, documentation and examples. Before committing, review the
  actual diff against the relevant sections and correct any violations.
- Follow the [integration guide](services/README.md) for service work
  and the [maintenance guide](MAINTAINING.md) for releases and regeneration.
- Update [ARCHITECTURE.md](ARCHITECTURE.md) only when a change introduces
  or revises an architectural principle, a major responsibility or a boundary
  between components. Keep feature behavior in the relevant guide, shared
  schema semantics in the [schema reference](SCHEMA.md) and implementation
  details alongside the code.
- Follow the [shared vocabulary](GLOSSARY.md) in filenames,
  code, tests and documentation. Use the same terms in Nix and Python.
  Preserve upstream names and public configuration keys. Extend the glossary
  when contributors need a shared term across components.
- Use names in guides, examples and recommendations wherever Apinix can
  resolve them. Keep supported ID fields in the generated references.
- Use Nix for development tools. Follow [Contributing](CONTRIBUTING.md)
  for validation. Run `nix fmt` and `nix flake check`. On Darwin, also run
  the relevant Linux checks on a configured builder.
- Review captures for secrets and generated settings for option changes.
- Make focused local commits. Do not push or deploy without permission.
- When a commit resolves a GitHub issue, add `Fixes #<number>` on its own
  line in the commit body.
