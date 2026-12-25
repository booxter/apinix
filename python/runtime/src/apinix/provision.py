"""Provision fresh servers and save their API keys privately."""

import argparse
import os
import subprocess
from collections.abc import Generator
from contextlib import contextmanager
from importlib.metadata import entry_points
from pathlib import Path
from tempfile import NamedTemporaryFile


def administrator_password() -> str:
    source = Path(os.environ["CREDENTIALS_DIRECTORY"]) / "password"
    return read_password(source)


def read_password(source: Path) -> str:
    password = source.read_text().rstrip("\r\n")
    if not password.strip():
        raise ValueError("Empty administrator password")
    return password


def provision_command(parser: argparse.ArgumentParser) -> None:
    services = parser.add_subparsers(dest="service", required=True)
    for entry in entry_points(group="apinix.provision"):
        command = services.add_parser(entry.name)
        command.add_argument("--url", required=True)
        command.add_argument("--administrator", required=True)
        command.add_argument("--password-file", type=Path, required=True)
        command.add_argument("--state-dir", type=Path, required=True)
        adapter = entry.load()
        if hasattr(adapter, "arguments"):
            adapter.arguments(command)
        command.set_defaults(provision=adapter.provision)


def provision(args: argparse.Namespace) -> Path:
    key = Path(args.state_dir) / "api-key"
    if key.exists():
        raise ValueError(f"Refusing to overwrite {key}")
    password = read_password(args.password_file)
    args.state_dir.mkdir(mode=0o700, parents=True, exist_ok=True)
    args.provision(args, password)
    return key


def require_fresh(state: Path, *, initialized: object) -> None:
    if (state / "api-key").exists():
        raise ValueError("Refusing to overwrite the saved API key")
    if not isinstance(initialized, bool):
        raise TypeError("Invalid initialization state")
    if initialized:
        raise ValueError("Server is already initialized. Supply an API key instead.")


def save_key(state: Path, key: object) -> None:
    if not isinstance(key, str) or not key:
        raise ValueError("Missing API key")
    # Publish the complete file atomically without replacing a concurrent key.
    with NamedTemporaryFile(mode="w", dir=state) as output:
        output.write(key)
        output.flush()
        os.link(output.name, state / "api-key")


@contextmanager
def temporary_server(command: list[str]) -> Generator[None]:
    # NixOS supplies a fixed argument vector. Server logs can contain secrets.
    with subprocess.Popen(  # noqa: S603
        command, stdout=subprocess.DEVNULL, stderr=subprocess.STDOUT
    ) as server:
        try:
            yield
        finally:
            server.terminate()
            try:
                server.wait(timeout=20)
            except subprocess.TimeoutExpired:
                server.kill()
                raise TimeoutError("Timed out stopping setup server") from None
