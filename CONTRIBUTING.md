# Contributing

## Make a change

Fork [Apinix](https://github.com/booxter/apinix), clone your fork and
create a branch from `main`. Run `nix develop` in the checkout. Python
commands in the shell use your local source files.

- For a new integration, follow [Adding a service](https://github.com/booxter/apinix/blob/main/services/README.md).
- For design decisions, see [Architecture](https://github.com/booxter/apinix/blob/main/ARCHITECTURE.md).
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
nix eval --impure --json -f nix/ci.nix --apply builtins.attrNames
nix build -L --no-link --impure -f nix/ci.nix docs
```

For website changes, run `nix run .#docs-serve` and open
[the local site](http://127.0.0.1:8000/).

## Send a pull request

Keep the patch focused. Review generated files for unexpected changes
and secrets. Commit release pins and captures separately from generated
settings schemas.

Push your branch to your fork and [open a pull request](https://github.com/booxter/apinix/compare)
against `main`. Explain what changed, why and how you tested it. Mention
any checks you couldn't run.
