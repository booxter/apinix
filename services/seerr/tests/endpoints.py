"""Serve media fixtures and record priorities sent by Seerr's test buttons."""

import json
from http.server import HTTPServer, SimpleHTTPRequestHandler
from pathlib import Path


class Endpoints(SimpleHTTPRequestHandler):
    def do_POST(self) -> None:
        payload = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        Path("/run/media-endpoints/priority").write_text(str(payload["priority"]))
        # Gotify includes its token in the URL. Keep it out of the access log.
        self.send_response_only(204)
        self.end_headers()


HTTPServer(("127.0.0.1", 8000), Endpoints).serve_forever()
