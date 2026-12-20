import shutil
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from threading import Thread

import pytest

from apinix_schema.servarr.server import serve
from apinix_schema.server import Server


class Handler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        if self.headers.get("X-Api-Key") != "test":
            self.send_error(401)
            return
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b'[{"name":"Webhook"}]')


def test_authenticated_templates() -> None:
    with HTTPServer(("127.0.0.1", 0), Handler) as http:
        thread = Thread(target=http.serve_forever)
        thread.start()
        try:
            server = Server(http.server_port, {"X-Api-Key": "test"})
            assert server.get("/schema") == [{"name": "Webhook"}]
            with pytest.raises(RuntimeError, match="HTTP 401"):
                Server(http.server_port, {"X-Api-Key": "invalid"}).get("/schema")
        finally:
            http.shutdown()
            thread.join()


def test_unexpected_exit() -> None:
    executable = shutil.which("false")
    assert executable
    with (
        pytest.raises(RuntimeError, match="exited during startup"),
        serve(Path(executable)),
    ):
        pytest.fail("Expected startup failure")
