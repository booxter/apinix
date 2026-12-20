import json
import os
import secrets
from collections.abc import Generator
from contextlib import contextmanager
from dataclasses import dataclass
from http import HTTPStatus
from http.client import HTTPConnection
from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic, sleep

from ..process import running


@dataclass(frozen=True)
class Server:
    port: int
    key: str

    def get(self, path: str) -> object:
        connection = HTTPConnection("127.0.0.1", self.port, timeout=15)
        try:
            connection.request("GET", path, headers={"X-Api-Key": self.key})
            response = connection.getresponse()
            if response.status != HTTPStatus.OK:
                raise RuntimeError(f"GET {path}: HTTP {response.status}")
            return json.load(response)
        finally:
            connection.close()


@contextmanager
def serve(executable: Path) -> Generator[Server]:
    # Each Nix build has a separate loopback interface and an empty data directory.
    server = Server(8787, secrets.token_hex(16))
    prefix = executable.name.upper()
    env = os.environ | {
        f"{prefix}__SERVER__BINDADDRESS": "127.0.0.1",
        f"{prefix}__SERVER__PORT": str(server.port),
        f"{prefix}__AUTH__APIKEY": server.key,
    }
    with (
        TemporaryDirectory() as data,
        running([str(executable), "-nobrowser", f"-data={data}"], env=env) as process,
    ):
        deadline = monotonic() + 90
        while process.poll() is None:
            try:
                server.get("/ping")
            except ConnectionRefusedError:
                if monotonic() >= deadline:
                    raise TimeoutError(f"{executable.name} did not start") from None
                sleep(0.2)
            else:
                yield server
                return
        raise RuntimeError(
            f"{executable.name} exited during startup ({process.returncode})"
        )
