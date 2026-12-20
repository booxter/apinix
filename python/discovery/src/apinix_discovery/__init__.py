"""Capture upstream API documents from packaged servers."""

import json


def openapi(data: bytes) -> dict[str, object]:
    """Check the envelope without discarding upstream extensions."""
    document = json.loads(data)
    if (
        not isinstance(document, dict)
        or not {"openapi", "info", "paths"} <= document.keys()
    ):
        raise ValueError("Expected an OpenAPI document")
    if "resources" in document or "sections" in document:
        raise ValueError("Unexpected Apinix metadata in OpenAPI document")
    return document
