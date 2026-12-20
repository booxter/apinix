from http import HTTPStatus
from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic, sleep
from urllib.error import HTTPError, URLError
from urllib.request import urlopen

from openapi_pydantic.v3.v3_0 import OpenAPI

from ..process import running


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
        deadline = monotonic() + 90
        while process.poll() is None:
            try:
                with urlopen(
                    "http://127.0.0.1:8096/api-docs/openapi.json", timeout=15
                ) as response:
                    return OpenAPI.model_validate_json(response.read())
            except HTTPError as error:
                if error.code != HTTPStatus.SERVICE_UNAVAILABLE:
                    raise
            except URLError as error:
                if not isinstance(error.reason, ConnectionRefusedError):
                    raise
            if monotonic() >= deadline:
                raise TimeoutError("Jellyfin did not start")
            sleep(0.25)
        raise RuntimeError(f"Jellyfin exited during startup ({process.returncode})")
