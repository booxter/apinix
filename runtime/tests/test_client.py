import pytest

from apinix.client import connect


def test_plain_http_requires_loopback() -> None:
    with pytest.raises(ValueError, match="loopback"):
        connect("http://example.org", {})
