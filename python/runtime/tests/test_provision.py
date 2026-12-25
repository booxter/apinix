from pathlib import Path

import pytest

from apinix.provision import save_key


def test_save_key_once(tmp_path: Path) -> None:
    save_key(tmp_path, "first")
    with pytest.raises(FileExistsError):
        save_key(tmp_path, "second")

    key = tmp_path / "api-key"
    assert key.read_text() == "first"
    assert key.stat().st_mode & 0o077 == 0
    assert list(tmp_path.iterdir()) == [key]
