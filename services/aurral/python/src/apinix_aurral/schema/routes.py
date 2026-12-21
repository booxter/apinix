"""Captured HTTP operations shared by both routers."""

from pathlib import Path
from typing import NotRequired, TypedDict

import msgspec

from apinix_schema.components import Schema


class Response(TypedDict, total=False):
    status: int | str
    output: Schema


class Route(TypedDict):
    handler: NotRequired[str]
    input: dict[str, Schema]
    responses: list[Response]


def read_routes(source: Path) -> dict[str, Route]:
    return msgspec.json.decode(
        (source / "routes.json").read_bytes(), type=dict[str, Route]
    )
