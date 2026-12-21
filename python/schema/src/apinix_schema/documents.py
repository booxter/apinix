"""Read published API documents."""

import json
import re
from collections.abc import Iterator
from pathlib import Path

from openapi_pydantic.v3.v3_0 import OpenAPI


def original(source: Path) -> dict[str, object]:
    return json.loads((source / "openapi.json").read_bytes())


def versioned(source: Path) -> Iterator[tuple[int, Path, OpenAPI]]:
    documents = sorted(source.glob("*/openapi.json"))
    if not documents:
        raise ValueError(f"No versioned OpenAPI documents under {source}")
    for path in documents:
        directory = path.parent
        match = re.fullmatch(r"v([0-9]+)", directory.name)
        if not match:
            raise ValueError(f"Invalid API directory: {directory.name}")
        yield int(match[1]), directory, OpenAPI.model_validate(original(directory))
