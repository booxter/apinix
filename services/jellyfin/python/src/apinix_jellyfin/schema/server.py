from pathlib import Path
from tempfile import TemporaryDirectory

from openapi_pydantic.v3.v3_0 import OpenAPI

from apinix_schema.process import running
from apinix_schema.server import Server


def discover(executable: Path) -> OpenAPI:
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
        return OpenAPI.model_validate_json(document)
