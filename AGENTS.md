# Working on Apinix

- Read [the architecture and principles](ARCHITECTURE.md) before changing
  code. Follow the [integration guide](services/README.md) for service work
  and the [maintenance guide](MAINTAINING.md) for releases and regeneration.
- Use Nix for development tools. Follow [Contributing](CONTRIBUTING.md)
  for validation. Run `nix fmt` and `nix flake check`. On Darwin, also run
  the relevant Linux checks on a configured builder.
- Review captures for secrets and generated settings for option changes.
  Commit the pin and capture separately from the translated schema.
- Make focused local commits. Do not push or deploy without permission.
