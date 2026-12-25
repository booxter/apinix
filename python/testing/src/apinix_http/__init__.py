"""Shared HTTP handlers for tests that inspect state across requests."""

import json
from collections.abc import Callable

from pytest_httpserver import HTTPServer
from werkzeug.wrappers import Request, Response


def serve_json(server: HTTPServer, path: str, value: object) -> None:
    """Serialize at GET time so writes to the same object are visible."""
    server.expect_request(path, method="GET").respond_with_handler(
        lambda _: Response(json.dumps(value), mimetype="application/json")
    )


def replace_json(target: dict[str, object]) -> Callable[[Request], Response]:
    """Replace the whole record so dropping an unmanaged field fails the test."""

    def replace(request: Request) -> Response:
        target.clear()
        target.update(request.get_json())
        return Response(status=204)

    return replace
