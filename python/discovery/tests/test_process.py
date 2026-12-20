import sys

import pytest

from apinix_discovery.process import read_output


def test_complete_output_from_long_running_process() -> None:
    writer = """
import sys
import time

with open(sys.argv[1], "wb") as output:
    output.write(b"x" * 200000)
    output.flush()
    time.sleep(0.05)
    output.write(b"end")

time.sleep(60)
"""
    assert (
        read_output([sys.executable, "-c", writer], timeout=5) == b"x" * 200000 + b"end"
    )


def test_discovery_failure() -> None:
    with pytest.raises(RuntimeError, match="status 2"):
        read_output([sys.executable, "-c", "raise SystemExit(2)"])


def test_discovery_timeout() -> None:
    with pytest.raises(TimeoutError):
        read_output([sys.executable, "-c", "import time; time.sleep(60)"], timeout=0.1)
