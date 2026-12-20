import hmac
import json
from dataclasses import dataclass, field
from pathlib import Path
from tempfile import NamedTemporaryFile

from .credentials import read_secret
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

    def read(self, source: str) -> str:
        if source not in self.values:
            if not self.path or not Path(source).is_absolute():
                raise ValueError(
                    "Masked credentials need an absolute path and a state file"
                )
            self.values[source] = read_secret(source)
        return self.values[source]

    def changed(self, resource: str, identifier: object, name: str, value: str) -> bool:
        identity = json.dumps([resource, identifier, name])
        digest = hmac.new(self.key, (identity + value).encode(), "sha256").hexdigest()
        self.pending[identity] = digest
        return self.previous.get(identity) != digest

    def save(self) -> None:
        if not self.path or self.pending == self.previous:
            return
        with NamedTemporaryFile(dir=self.path.parent, mode="w", delete=False) as output:
            json.dump(self.pending, output)
        Path(output.name).replace(self.path)


@dataclass(frozen=True, kw_only=True)
class MaskedFields:
    credentials: Credentials
    label: str
    identifier: object
    verify: bool

    def update(
        self, key: str, source: str, record: dict[str, object], value_field: str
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
