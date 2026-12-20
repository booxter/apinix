import pytest

from apinix_servarr.discovery.swagger import versions


def test_multiple_documents() -> None:
    assert versions(b'\xef\xbb\xbf"v3"\n"v10"\n') == [3, 10]


@pytest.mark.parametrize(
    ("output", "message"),
    [
        (b"", "no versioned"),
        (b'"v1"\n"preview"', "Unexpected Swagger"),
        (b'"v1"\n"v2', "Unterminated string"),
    ],
)
def test_incomplete_or_unsupported_inventory(output: bytes, message: str) -> None:
    with pytest.raises(ValueError, match=message):
        versions(output)
