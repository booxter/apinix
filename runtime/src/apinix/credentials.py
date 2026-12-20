import hashlib
import os
from pathlib import Path

from .reconcile import Settings
from .records import mapping


def read_secret(source: str) -> str:
    if not Path(source).is_absolute():
        raise ValueError("Credentials need an absolute path")
    directory = os.environ.get("CREDENTIALS_DIRECTORY")
    path = (
        Path(directory) / hashlib.sha256(source.encode()).hexdigest()
        if directory
        else Path(source)
    )
    value = path.read_text().rstrip("\r\n")
    if not value:
        raise ValueError("Empty credential")
    return value


def resolve_secrets(model: Settings, desired: Settings) -> Settings:
    properties = mapping(model.get("properties", {}), "properties")
    result: Settings = {}
    for name, value in desired.items():
        field = mapping(properties.get(name, {}), name)
        target = field.get("secretFor")
        if isinstance(target, str):
            if not isinstance(value, str):
                raise TypeError(f"{name} requires a file path")
            result[target] = read_secret(value)
        elif isinstance(value, dict) and "properties" in field:
            result[name] = resolve_secrets(field, value)
        elif isinstance(value, list) and "items" in field:
            item = mapping(field["items"], name)
            result[name] = [
                resolve_secrets(item, entry) if isinstance(entry, dict) else entry
                for entry in value
            ]
        else:
            result[name] = value
    return result
