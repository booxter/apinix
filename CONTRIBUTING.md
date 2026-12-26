# Contributing

## Make a change

Fork [Apinix](https://github.com/booxter/apinix), clone your fork and
create a branch from `main`. Run `nix develop` in the checkout. Python
commands in the shell use your local source files.

- For a new integration, follow [Adding a service](https://github.com/booxter/apinix/blob/main/services/README.md).
- For design decisions, see [Architecture](https://github.com/booxter/apinix/blob/main/ARCHITECTURE.md).
- For shared terms and field semantics, see the [glossary](https://github.com/booxter/apinix/blob/main/GLOSSARY.md) and [schema reference](https://github.com/booxter/apinix/blob/main/SCHEMA.md).
- For releases, generated files and website changes, see [Maintaining Apinix](https://github.com/booxter/apinix/blob/main/MAINTAINING.md).

## Test your patch

Run `pytest` in the Python project you changed. To run all Python tests
from the repository root, use

```sh
pytest --import-mode=importlib python/*/tests services/*/python/tests \
  python/tests services/*/tests/test_upstream.py
```

Add new files to Git so Nix sees them. Then run

```sh
nix fmt
nix flake check
```

For service changes, test against the packaged application. On macOS
use a Linux builder for the relevant check. For example, to test Radarr,
run `nix build --no-link .#checks.x86_64-linux.radarr-v3`.

To reproduce a CI job, list the Linux check groups and build the one
you need. For example, to run the documentation checks, use

```sh
nix eval --impure --json -f nix/ci --apply builtins.attrNames
nix build -L --no-link --impure -f nix/ci docs
```

For website changes, run `nix run .#docs-serve` and open
[the local site](http://127.0.0.1:8000/).

## Check declaration validation

Run the shared cases against NixOS options, the CLI's offline manifest
loader and the editor's Draft 7 JSON Schema. Each check compares its
result with the expected outcome. Nix also checks that accepted values
survive option evaluation unchanged unless a case supplies a `normalized`
declaration. Both Nix and the CLI check those resolved values.

Generate cases from the model for shared rules. Keep handwritten cases
for service behavior that needs independent evidence. For comparisons
between entries or arbitrary plugin keys that Draft 7 cannot express,
use `beyond_draft7` in the generator. The editor check still runs and
must accept the declaration. Nix and the CLI must reject it.

```sh
nix build -L --no-link --impure -f nix/ci validation
```

To investigate a failure, find the reported case name in
`<app>/<release>/<api>/cases.json` under the output path printed by

```sh
nix build --no-link --print-out-paths .#checks.x86_64-linux.validation-cases
```

The adjacent `model.json` contains the translated settings used by all
three checks. Rerun a single check by replacing `validation-cases` with
`validation-nixos`, `validation-cli` or `validation-json-schema`. Use your
local system in place of `x86_64-linux` for a native build.

## Send a pull request

Keep the patch focused. Review generated files for unexpected changes
and secrets.

Push your branch to your fork and [open a pull request](https://github.com/booxter/apinix/compare)
against `main`. Explain what changed, why and how you tested it. Mention
any checks you couldn't run.
