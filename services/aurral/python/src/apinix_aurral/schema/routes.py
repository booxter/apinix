"""Captured HTTP operations."""

from pathlib import Path
from typing import TypedDict

import msgspec

from apinix_schema.components import Schema


class Response(TypedDict, total=False):
    status: int | str
    output: Schema


class Route(TypedDict):
    input: dict[str, Schema]
    responses: list[Response]


def read_routes(source: Path) -> dict[str, Route]:
    return msgspec.json.decode(
        (source / "routes.json").read_bytes(), type=dict[str, Route]
    )
