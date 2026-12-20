import os
import secrets
from collections.abc import Generator
from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory

from apinix_discovery.process import running
from apinix_discovery.server import Server


@contextmanager
def serve(executable: Path) -> Generator[Server]:
    # Each Nix build has a separate loopback interface and an empty data directory.
    key = secrets.token_hex(16)
    server = Server(8787, {"X-Api-Key": key})
    prefix = executable.name.upper()
    env = os.environ | {
        f"{prefix}__SERVER__BINDADDRESS": "127.0.0.1",
        f"{prefix}__SERVER__PORT": str(server.port),
        f"{prefix}__AUTH__APIKEY": key,
    }
    with (
        TemporaryDirectory() as data,
        running([str(executable), "-nobrowser", f"-data={data}"], env=env) as process,
    ):
        server.wait(process, "/ping")
        yield server
