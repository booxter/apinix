"""Keep first-run credentials private across interrupted setup attempts."""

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


def begin_setup(state: Path, server_id: str, *, initialized: bool) -> None:
    if not server_id:
        raise ValueError("Missing server identity")
    pending = state / "pending"
    if pending.exists():
        if pending.read_text() != server_id:
            raise ValueError("Server changed during setup")
    elif initialized:
        raise ValueError("Server is already initialized. Supply apiKeyFile.")
    else:
        pending.write_text(server_id)


def save_key(state: Path, key: object) -> None:
    if not isinstance(key, str) or not key:
        raise ValueError("Missing API key")
    with NamedTemporaryFile(mode="w", dir=state, delete=False) as output:
        output.write(key)
    Path(output.name).replace(state / "api-key")
    (state / "pending").unlink()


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
