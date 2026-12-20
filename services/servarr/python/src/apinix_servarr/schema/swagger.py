import json
import re
from collections.abc import Iterator
from pathlib import Path

from openapi_pydantic.v3.v3_0 import OpenAPI

from apinix_schema.process import read_output


def versions(output: bytes) -> list[int]:
    result = []
    for line in output.decode("utf-8-sig").splitlines():
        name = json.loads(line)
        if not isinstance(name, str) or not re.fullmatch(r"v[0-9]+", name):
            raise ValueError(f"Unexpected Swagger document name: {name!r}")
        result.append(int(name[1:]))
    if not result:
        raise ValueError("The assembly has no versioned Swagger documents")
    return result


def documents(assembly: Path) -> Iterator[tuple[int, OpenAPI]]:
    names = read_output(["dotnet-swagger", "list", "--output"], str(assembly))
    for version in versions(names):
        data = read_output(
            ["dotnet-swagger", "tofile", "--output"], str(assembly), f"v{version}"
        )
        yield version, OpenAPI.model_validate_json(data.decode("utf-8-sig"))
