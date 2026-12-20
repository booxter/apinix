# Contributing

Use `nix develop` for local tooling. Run `nix fmt` and `nix flake check`
before submitting a change.

## Update the website

Run `nix run .#docs-serve` and open [the local site](http://127.0.0.1:8000/).
Stop and restart the command after edits. To build without serving, run
`nix build .#docs`.

Keep guides short. Start with a task and a working example. Leave
application release numbers out of the text. The site generates the
service list and API options from the same modules and schemas users get.

- Put general guides in `docs/guides/` and link them in `nix/docs.nix`.
- Put shared advice for a family in `services/<family>/docs/guide.md`.
- Add a standalone NixOS module in `docs/examples/<application>.nix`
  under the family directory. The service page includes it automatically.
  Keep extra examples in that directory too. See the Servarr guide for
  how to include them.

Add new files to Git so Nix sees them. Run `nix flake check` to check
the examples, option coverage and site links. Only commit the sources.
The workflow publishes the site after checks pass on `main`.

## Add a service

Register each service family in `services/default.nix`.
Keep its NixOS module, schema builds and integration tests together under
`services/<family>/`. Put discovery in `schema/`, authentication and any
custom reconciliation in `runtime/`, and their tests in `tests/schema/`
and `tests/runtime/` within that family. Nix packages the registered
families as Python entry points for both commands.

Describe ordinary reads, writes, field names and references in the generated
schema. Keep code for multi-step operations such as plugin installation in
the service adapter. Use synthetic examples
to test shared code without depending on a particular service.

Run `nix run .#update-schemas` after updating nixpkgs. On macOS this
needs an x86_64 Linux builder. Review the diff, including removed versions.

For Servarr, the build reads OpenAPI from each packaged assembly and starts
a temporary server to discover provider fields. It never contacts your
running services. If SwaggerGen changes, add the matching upstream tag in
`nix/swagger-cli.nix` and its NuGet dependencies in `nix/swagger/`.
`nix flake check` compares two independent builds with the committed schemas.

Each API gets a NixOS check named `<application>-v<version>`. On Darwin,
use a Linux builder, for example
`nix build --no-link .#checks.x86_64-linux.sonarr-v5`.
If an API cannot be tested, list its number in the application's
`untested` list in `services/servarr/applications.nix`
and document why.

Start with a small, independently testable resource. Prefer a versioned
upstream API specification. Let the server validate declarations and use
read-back to detect ignored changes. Reserve local workarounds for issues
that prevent safe reconciliation, and document why they are necessary.

Include a NixOS test that applies the declaration to the real service,
checks convergence and corrects drift without changing unmanaged fields.
