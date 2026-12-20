import hashlib
import os
from pathlib import Path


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
