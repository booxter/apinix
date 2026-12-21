import os
from pathlib import Path

from openapi_spec_validator import validate

from apinix_audiobookshelf.schema.openapi import discover


def test_discovered_api() -> None:
    for source in Path(os.environ["AUDIOBOOKSHELF_UPSTREAM"]).iterdir():
        api = discover(source)
        validate(api)
        paths = api["paths"]
        assert isinstance(paths, dict)
        assert "post" in paths["/api/authorize"]
        assert "patch" in paths["/api/settings"]
        assert "get" in paths["/api/items/{id}/ebook"]
        assert "get" in paths["/api/items/{id}/ebook/{fileid}"]
