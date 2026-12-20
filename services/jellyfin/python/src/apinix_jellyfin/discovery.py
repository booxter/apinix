import json
from collections.abc import Iterator
from pathlib import Path
from tempfile import TemporaryDirectory

from apinix_discovery import openapi
from apinix_discovery.process import running
from apinix_discovery.server import Server


def discover(executable: Path, stores: Path) -> Iterator[tuple[str, object]]:
    # The packaged server publishes its own document before first-run setup.
    with (
        TemporaryDirectory() as root,
        running(
            [
                str(executable),
                "--datadir",
                f"{root}/data",
                "--cachedir",
                f"{root}/cache",
            ]
        ) as process,
    ):
        document = Server(8096).wait(process, "/api-docs/openapi.json")
    yield "openapi.json", openapi(document)
    yield "stores.json", json.loads(stores.read_bytes())
