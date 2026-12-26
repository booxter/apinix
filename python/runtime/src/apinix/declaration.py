"""Read a declaration without consulting credentials or the network."""

import json
import warnings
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
    yaml = path.suffix.lower() in {".yaml", ".yml"}
    return mapping(read_document(path, yaml=yaml), "manifest")


def read_document(path: Path, *, yaml: bool) -> object:
    data = path.read_bytes()
    if not yaml:
        return json.loads(data, object_pairs_hook=unique)
    try:
        # Parser warnings can quote private input, including duplicate anchors.
        with warnings.catch_warnings():
            warnings.simplefilter("error")
            raw = YAML(typ="safe", pure=True).load(data)
        # Reject YAML-only values and keys before passing them to the JSON model.
        encoded = json.dumps(raw, allow_nan=False)
    except (YAMLError, TypeError, ValueError, RecursionError, Warning):
        raise ValueError(
            "Invalid YAML. Use JSON-compatible values and unique string keys."
        ) from None
    decoded = json.loads(encoded)
    if decoded != raw:
        raise ValueError("Expected string keys")
    return decoded
