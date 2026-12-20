import shutil
from pathlib import Path

import pytest

from apinix_discovery.cli import main


def test_failed_startup(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    executable = shutil.which("false")
    assert executable
    output = tmp_path / "capture"
    with pytest.raises(SystemExit) as failure:
        main(
            [
                "jellyfin",
                "stores.json",
                "--executable",
                executable,
                "--output",
                str(output),
            ]
        )
    assert failure.value.code == 2
    assert "exited during startup" in capsys.readouterr().err
    assert not output.exists()
