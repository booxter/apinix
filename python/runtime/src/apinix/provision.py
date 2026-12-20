"""Keep first-run credentials private across interrupted setup attempts."""

import os
import subprocess
from collections.abc import Generator
from contextlib import contextmanager
from pathlib import Path
from tempfile import NamedTemporaryFile


def administrator_password() -> str:
    source = Path(os.environ["CREDENTIALS_DIRECTORY"]) / "password"
    password = source.read_text().rstrip("\r\n")
    if not password.strip():
        raise ValueError("Empty administrator password")
    return password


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
