import json
import os
from pathlib import Path

import pytest

from apinix.catalog import select_version


def test_selection() -> None:
    path = Path(os.environ.get("APINIX_SELECTION", "lib/tests/version-selection.json"))
    for version, expected in json.loads(path.read_bytes()):
        available = ["1", "2", "3"]
        if expected:
            assert select_version(available, version, strict=False) == expected
        else:
            with pytest.raises(ValueError, match="No schema"):
                select_version(available, version, strict=False)
        if version != expected:
            with pytest.raises(ValueError, match="No schema"):
                select_version(available, version, strict=True)
