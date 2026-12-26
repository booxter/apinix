import hashlib
import os
from dataclasses import dataclass, field
from pathlib import Path
from tempfile import NamedTemporaryFile

from .declaration import read_document
from .reconcile import Settings
from .records import mapping


def write_private(path: Path, contents: str, *, replace: bool = False) -> None:
    """Publish a complete private file, preserving existing credentials by default."""
    with NamedTemporaryFile(
        mode="w", encoding="utf-8", dir=path.parent, delete_on_close=False
    ) as output:
        output.write(contents)
        # Close before publication. The context removes any remaining temporary file.
        output.close()
        temporary = Path(output.name)
        if replace:
            temporary.replace(path)
        else:
            # A separate existence check would race with other writers.
            path.hardlink_to(temporary)


@dataclass(frozen=True)
class Embedded:
    value: str = field(repr=False)


def credential_path(source: str) -> Path:
    if not Path(source).is_absolute():
        raise ValueError("Credentials need an absolute path")
    directory = os.environ.get("CREDENTIALS_DIRECTORY")
    return (
        Path(directory) / hashlib.sha256(source.encode()).hexdigest()
        if directory
        else Path(source)
    )


def read_runtime_file(spec: Settings, default: str = "yaml") -> object:
    path = credential_path(str(spec["path"]))
    format_name = spec.get("format", default)
    if format_name == "text":
        return path.read_text().rstrip("\r\n")
    return read_document(path, yaml=format_name == "yaml")


def read_secret(source: object) -> str:
    if isinstance(source, Embedded):
        value = source.value
    elif isinstance(source, str):
        value = credential_path(source).read_text()
    else:
        raise TypeError("Expected a credential source")
    value = value.rstrip("\r\n")
    if not value:
        raise ValueError("Empty credential")
    return value


def embed_secrets(model: Settings, desired: Settings) -> None:
    """Restore declaration keys used by creation checks and resource handlers."""
    properties = mapping(model.get("properties", {}), "properties")
    for key, raw in properties.items():
        field = mapping(raw, key)
        if "secretFor" in field:
            name = key.removesuffix("File")
            if key in desired:
                raise ValueError("Private collections cannot refer to credential files")
            if name in desired:
                desired[key] = Embedded(str(desired.pop(name)))
            continue
        value = desired.get(key)
        if isinstance(value, dict):
            embed_secrets(field, value)
        elif isinstance(value, list) and "items" in field:
            for item in value:
                if isinstance(item, dict):
                    embed_secrets(mapping(field["items"], key), item)


def resolve_secrets(model: Settings, desired: Settings) -> Settings:
    properties = mapping(model.get("properties", {}), "properties")
    result: Settings = {}
    for name, value in desired.items():
        field = mapping(properties.get(name, {}), name)
        target = field.get("secretFor")
        if isinstance(target, str):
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
