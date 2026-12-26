"""Provision fresh servers and save their API keys privately."""

import argparse
import os
import subprocess
from collections.abc import Callable, Generator
from contextlib import contextmanager
from importlib.metadata import entry_points
from pathlib import Path

import httpx

from .credentials import write_private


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
        module = entry.load()
        if hasattr(module, "arguments"):
            module.arguments(command)
        command.set_defaults(provision=module.provision)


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
    write_private(state / "api-key", key)


def local_parser(description: str | None) -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=description)
    parser.add_argument("administrator")
    return parser


def provision_local(
    service: str,
    parser: argparse.ArgumentParser,
    server: Callable[[argparse.Namespace], tuple[list[str], str]],
    provision: Callable[[argparse.Namespace, str], None],
) -> int:
    """Run the same provisioning function as the CLI against a temporary server."""
    args = parser.parse_args()
    try:
        # The module lists Apinix state before any service data directories.
        args.state_dir = Path(os.environ["STATE_DIRECTORY"].split(":")[0])
        password = read_password(Path(os.environ["CREDENTIALS_DIRECTORY"]) / "password")
        command, args.url = server(args)
        with temporary_server(command):
            provision(args, password)
    except (
        KeyError,
        OSError,
        RuntimeError,
        TypeError,
        ValueError,
        httpx.HTTPError,
        httpx.InvalidURL,
    ) as error:
        parser.exit(1, f"{service} setup failed: {error}\n")
    return 0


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
