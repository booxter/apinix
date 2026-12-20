import pytest

from apinix_schema.servarr.swagger import versions


def test_multiple_documents() -> None:
    assert versions(b'\xef\xbb\xbf"v3"\n"v10"\n') == [3, 10]


@pytest.mark.parametrize("output", [b"", b'"v1"\n"preview"', b'"v1"\n"v2'])
def test_incomplete_or_unsupported_inventory(output: bytes) -> None:
    with pytest.raises(ValueError):
        versions(output)
