"""Check the public index against the files a consumer can download."""

import json
import sys
from pathlib import Path


def check_service(directory: Path) -> None:
    index = json.loads((directory / "availability.json").read_bytes())
    assert index["service"] == directory.name
    expected = {}
    for path in directory.rglob("discovered/openapi.json"):
        document = json.loads(path.read_bytes())
        release = document["x-apinix-release"]
        assert release["service"] == directory.name
        package = release["packageVersion"]
        version = release["apiVersion"]
        identity = package if version is None else f"{package}/v{version}"
        folder = path.parent.parent
        if folder == directory / identity:
            expected[identity] = {
                "packageVersion": package,
                "apiVersion": version,
                "upstream": (folder / "openapi.json").exists(),
            }
    assert expected, directory
    assert index["releases"] == expected, directory


for service in (Path(sys.argv[1]) / "api").iterdir():
    check_service(service)
