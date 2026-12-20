import json
import re
from collections.abc import Iterator
from pathlib import Path

from apinix_discovery import openapi
from apinix_discovery.process import read_output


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


def documents(assembly: Path) -> Iterator[tuple[int, dict[str, object]]]:
    names = read_output(["dotnet-swagger", "list", "--output"], str(assembly))
    for version in versions(names):
        data = read_output(
            ["dotnet-swagger", "tofile", "--output"], str(assembly), f"v{version}"
        )
        yield version, openapi(data)
