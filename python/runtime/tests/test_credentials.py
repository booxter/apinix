from pathlib import Path
from typing import TYPE_CHECKING

import pytest

from apinix.credentials import Embedded, resolve_secrets, write_private

if TYPE_CHECKING:
    from apinix.reconcile import Settings


def test_private_file_requires_explicit_replacement(tmp_path: Path) -> None:
    path = tmp_path / "credential"
    write_private(path, "first")
    assert path.stat().st_mode & 0o077 == 0
    with pytest.raises(FileExistsError):
        write_private(path, "second")
    assert path.read_text() == "first"
    assert list(tmp_path.iterdir()) == [path]

    write_private(path, "second", replace=True)
    assert path.read_text() == "second"
    assert path.stat().st_mode & 0o077 == 0
    assert list(tmp_path.iterdir()) == [path]


def test_failed_write_preserves_private_state(tmp_path: Path) -> None:
    path = tmp_path / "state"
    write_private(path, "previous")
    with pytest.raises(UnicodeEncodeError):
        write_private(path, "invalid\ud800", replace=True)
    assert path.read_text() == "previous"
    assert list(tmp_path.iterdir()) == [path]


def test_failed_replacement_cleans_up(tmp_path: Path) -> None:
    path = tmp_path / "directory"
    path.mkdir()
    with pytest.raises(IsADirectoryError):
        write_private(path, "secret", replace=True)
    assert path.is_dir()
    assert list(tmp_path.iterdir()) == [path]


@pytest.mark.parametrize("embedded", [False, True])
def test_nested_credentials(tmp_path: Path, *, embedded: bool) -> None:
    path = tmp_path / "password"
    path.write_text("secret\n")
    options = {"properties": {"PasswordFile": {"secretFor": "Password"}}}
    model: Settings = {"properties": {"Server": options, "Hosts": {"items": options}}}
    source = Embedded("secret") if embedded else str(path)
    entry = {"PasswordFile": source, "Name": "first"}
    result = resolve_secrets(model, {"Server": entry, "Hosts": [entry]})
    expected = {"Password": "secret", "Name": "first"}
    assert result == {"Server": expected, "Hosts": [expected]}
