import json
import subprocess
from dataclasses import dataclass, field
from http import HTTPStatus
from http.client import HTTPConnection
from time import monotonic, sleep


class UnavailableError(RuntimeError):
    pass


@dataclass(frozen=True)
class Server:
    port: int
    headers: dict[str, str] = field(default_factory=dict)

    def read(self, path: str) -> bytes:
        connection = HTTPConnection("127.0.0.1", self.port, timeout=15)
        try:
            connection.request("GET", path, headers=self.headers)
            response = connection.getresponse()
            if response.status == HTTPStatus.SERVICE_UNAVAILABLE:
                raise UnavailableError(f"GET {path}: HTTP 503")
            if response.status != HTTPStatus.OK:
                raise RuntimeError(f"GET {path}: HTTP {response.status}")
            return response.read()
        finally:
            connection.close()

    def get(self, path: str) -> object:
        data = self.read(path)
        if any(value.encode() in data for value in self.headers.values()):
            raise ValueError(f"GET {path}: response contains discovery credentials")
        return json.loads(data)

    def wait(self, process: subprocess.Popen[bytes], path: str) -> bytes:
        """Return the first successful probe so it can serve as the document."""
        deadline = monotonic() + 90
        while process.poll() is None:
            try:
                return self.read(path)
            except (ConnectionRefusedError, UnavailableError):
                if monotonic() >= deadline:
                    raise TimeoutError(f"Server did not start at {path}") from None
                sleep(0.25)
        raise RuntimeError(f"Server exited during startup ({process.returncode})")
