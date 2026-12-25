from pathlib import Path

import pytest

from apinix.provision import save_key


def test_save_key_once(tmp_path: Path) -> None:
    save_key(tmp_path, "first")
    with pytest.raises(FileExistsError):
        save_key(tmp_path, "second")

    assert (tmp_path / "api-key").read_text() == "first"
