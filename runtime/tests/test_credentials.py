from pathlib import Path
from typing import TYPE_CHECKING

from apinix.credentials import resolve_secrets

if TYPE_CHECKING:
    from apinix.reconcile import Settings


def test_nested_credential_files(tmp_path: Path) -> None:
    path = tmp_path / "password"
    path.write_text("secret\n")
    options = {"properties": {"PasswordFile": {"secretFor": "Password"}}}
    model: Settings = {"properties": {"Server": options, "Hosts": {"items": options}}}
    entry = {"PasswordFile": str(path), "Name": "first"}
    result = resolve_secrets(model, {"Server": entry, "Hosts": [entry]})
    expected = {"Password": "secret", "Name": "first"}
    assert result == {"Server": expected, "Hosts": [expected]}
