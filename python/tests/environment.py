"""Check installed adapters with only the dependencies of the selected CLI."""

import sys
from importlib.metadata import entry_points
from importlib.util import find_spec


def check(component: str, families: list[str]) -> None:
    adapters = entry_points(group=f"apinix.{component}")
    assert sorted(entry.name for entry in adapters) == sorted(families)
    for adapter in adapters:
        module = adapter.load()
        if component == "runtime":
            assert callable(module.run)
        else:
            assert callable(module.generate)

    if component == "runtime":
        for name in ("apinix_schema", "openapi_pydantic", "pydantic"):
            assert find_spec(name) is None, name
    else:
        assert find_spec("apinix") is None


if __name__ == "__main__":
    check(sys.argv[1], sys.argv[2:])
