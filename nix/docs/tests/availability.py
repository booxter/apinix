"""Check the public index against the files a consumer can download."""

import json
import sys
from pathlib import Path

import yaml

SITE = yaml.safe_load(Path("base.yml").read_bytes())["site_url"]
METHODS = {"get", "put", "post", "delete", "options", "head", "patch", "trace"}


def check_operations(index: dict, folder: Path, identity: str) -> None:
    version = index["releases"][identity]["apiVersion"]
    for key, directory in (
        ("operations", folder / "discovered"),
        ("upstreamOperations", folder),
    ):
        spec = directory / "openapi.json"
        routes = json.loads(spec.read_bytes())["paths"] if spec.exists() else {}
        expected = {
            (method.upper(), path)
            for path, resource in routes.items()
            for method in METHODS.intersection(resource)
        }
        actual = set()
        for operation, members in index.get(key, {}).items():
            if identity in members:
                method, path = operation.split(" ", 1)
                actual.add((method, path.replace("/api/v…", f"/api/v{version}", 1)))
        assert actual == expected, (spec, actual ^ expected)


def check_fields(index: dict, directory: Path, identity: str) -> None:
    for view in ("options", "declarations"):
        fields = directory.parents[1] / view / directory.name / identity / "fields.json"
        if not fields.exists():
            assert view not in index
            continue
        expected = json.loads(fields.read_bytes())
        actual = {key for key, members in index[view].items() if identity in members}
        assert actual == expected.keys(), (fields, actual ^ expected.keys())


def check_service(directory: Path) -> None:
    index = json.loads((directory / "availability.json").read_bytes())
    assert index["service"] == directory.name
    expected = {}
    for path in directory.rglob("discovered/openapi.json"):
        document = json.loads(path.read_bytes())
        assert document["x-apinix-availability"]["url"] == (
            f"{SITE}api/{directory.name}/availability.json"
        )
        release = document["x-apinix-release"]
        assert release["service"] == directory.name
        package = release["packageVersion"]
        version = release["apiVersion"]
        identity = package if version is None else f"{package}/v{version}"
        folder = path.parent.parent
        if folder == directory / identity:
            check_operations(index, folder, identity)
            check_fields(index, directory, identity)
            expected[identity] = {
                "packageVersion": package,
                "apiVersion": version,
                "upstream": (folder / "openapi.json").exists(),
            }
    assert expected, directory
    assert index["releases"] == expected, directory
    for key in ("operations", "upstreamOperations", "options", "declarations"):
        for members in index.get(key, {}).values():
            assert members
            assert len(members) == len(set(members))
            assert set(members) <= expected.keys()


for service in (Path(sys.argv[1]) / "api").iterdir():
    check_service(service)
