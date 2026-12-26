import hmac
import json
import re
from dataclasses import dataclass, field
from pathlib import Path

from .credentials import read_secret, write_private
from .records import mapping


@dataclass
class Credentials:
    """Remember successful writes because providers mask secrets on readback."""

    path: Path | None
    key: bytes = field(repr=False)
    previous: dict[str, object] = field(default_factory=dict)
    pending: dict[str, str] = field(default_factory=dict)
    values: dict[str, str] = field(default_factory=dict, repr=False)

    def __post_init__(self) -> None:
        if self.path and self.path.exists():
            self.previous = mapping(
                json.loads(self.path.read_bytes()), "credential state"
            )

    def read(self, source: object) -> str:
        if not self.path:
            raise ValueError("Masked credentials need a state file")
        if not isinstance(source, str):
            return read_secret(source)
        if source not in self.values:
            self.values[source] = read_secret(source)
        return self.values[source]

    def private_name(self, name: str) -> str:
        return hmac.new(self.key, name.encode(), "sha256").hexdigest()

    def changed(self, resource: str, identifier: object, name: str, value: str) -> bool:
        identity = json.dumps([resource, identifier, name])
        digest = hmac.new(self.key, (identity + value).encode(), "sha256").hexdigest()
        key = self.private_name(identity)
        self.pending[key] = digest
        return self.previous.get(key) != digest

    def save(self) -> None:
        if not self.path:
            return

        # Partial declarations leave other credentials alone. Keep only private keys.
        updated = {
            key: digest
            for key, digest in self.previous.items()
            if re.fullmatch(r"[0-9a-f]{64}", key)
        }
        updated.update(self.pending)
        if updated != self.previous:
            write_private(self.path, json.dumps(updated), replace=True)


@dataclass(frozen=True, kw_only=True)
class MaskedFields:
    credentials: Credentials
    label: str
    identifier: object
    verify: bool
    private: bool = False
    secret_fields: frozenset[str] = frozenset()

    def update(
        self, key: str, source: object, record: dict[str, object], value_field: str
    ) -> None:
        secret = self.credentials.read(source)
        changed = self.identifier is None or self.credentials.changed(
            self.label, self.identifier, key, secret
        )
        stored = record.get(value_field)
        if self.verify:
            if not stored:
                raise ValueError(f"{self.label}: credential {key} missing after update")
        elif changed or not stored:
            record[value_field] = secret
