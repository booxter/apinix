"""Read a declaration without consulting credentials or the network."""

import json
from pathlib import Path

from ruamel.yaml import YAML
from ruamel.yaml.error import YAMLError

from .reconcile import Settings
from .records import mapping


def unique(pairs: list[tuple[str, object]]) -> Settings:
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("Duplicate declaration key")
    return result


def read_config(path: Path) -> Settings:
    data = path.read_bytes()
    if path.suffix.lower() not in {".yaml", ".yml"}:
        return mapping(json.loads(data, object_pairs_hook=unique), "manifest")
    try:
        raw = YAML(typ="safe", pure=True).load(data)
        # Reject YAML-only values and keys before passing them to the JSON model.
        encoded = json.dumps(raw, allow_nan=False)
    except (YAMLError, TypeError, ValueError, RecursionError):
        raise ValueError(
            "Invalid YAML. Use JSON-compatible values and unique string keys."
        ) from None
    if json.loads(encoded) != raw:
        raise ValueError("Expected string keys")
    return mapping(raw, "manifest")
